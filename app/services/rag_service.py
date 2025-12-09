from typing import List, Dict, Any, Optional
import google.generativeai as genai
from supabase import create_client, Client
import numpy as np
from app.config import settings
from app.services.embedding_service import embedding_service
from app.services.image_service import image_service
import json
import time
import asyncio
from collections import deque
from threading import Lock

class RateLimiter:
    """Simple rate limiter to prevent hitting API limits"""
    def __init__(self, max_requests: int = 10, time_window: int = 60):
        self.max_requests = max_requests
        self.time_window = time_window
        self.requests = deque()
        self.lock = Lock()
    
    def wait_if_needed(self):
        """Wait if we've hit the rate limit"""
        with self.lock:
            now = time.time()
            # Remove old requests outside the time window
            while self.requests and self.requests[0] < now - self.time_window:
                self.requests.popleft()
            
            if len(self.requests) >= self.max_requests:
                # Wait until the oldest request expires
                wait_time = self.requests[0] + self.time_window - now + 1
                if wait_time > 0:
                    print(f"Rate limit reached. Waiting {wait_time:.1f}s...")
                    time.sleep(wait_time)
                    # Clean up again after waiting
                    now = time.time()
                    while self.requests and self.requests[0] < now - self.time_window:
                        self.requests.popleft()
            
            self.requests.append(now)

class RAGService:
    """
    Service for Retrieval-Augmented Generation (RAG).
    Handles document retrieval and LLM response generation.
    """
    
    # Class-level rate limiter (10 requests per minute to be safe)
    rate_limiter = RateLimiter(max_requests=10, time_window=60)
    
    # Fallback models list (will rotate through these on rate limit)
    FALLBACK_MODELS = [
        'gemini-1.5-flash',
        'gemini-1.5-flash-latest', 
        'gemini-1.5-pro',
        'gemini-pro',
        'gemini-1.0-pro',
    ]
    
    def __init__(self):
        # Initialize Supabase client
        try:
            self.supabase: Client = create_client(
                settings.supabase_url,
                settings.supabase_service_key
            )
        except Exception as e:
            print(f"RAG Service: Supabase client initialization failed: {e}")
            self.supabase = None
            
        # Initialize Gemini with multiple models for fallback
        self.models = []
        self.current_model_index = 0
        
        try:
            genai.configure(api_key=settings.google_api_key)
            
            # List available models (for logging only)
            try:
                available_models = []
                for m in genai.list_models():
                    if 'generateContent' in m.supported_generation_methods:
                        available_models.append(m.name)
                print(f"DEBUG: Available Gemini models: {len(available_models)} found")
            except Exception as e:
                print(f"DEBUG: Failed to list models (continuing anyway): {e}")
            
            # Initialize ALL fallback models - don't check availability, just try to add them
            for model_name in self.FALLBACK_MODELS:
                try:
                    model = genai.GenerativeModel(model_name)
                    self.models.append({'name': model_name, 'model': model, 'rate_limited': False})
                    print(f"RAG Service: Added fallback model: {model_name}")
                except Exception as e:
                    print(f"RAG Service: Could not add model {model_name}: {e}")
            
            if not self.models:
                # Last resort - try default
                self.models.append({'name': 'gemini-pro', 'model': genai.GenerativeModel('gemini-pro'), 'rate_limited': False})
            
            print(f"RAG Service: {len(self.models)} models ready for fallback")
                    
        except Exception as e:
            print(f"RAG Service: Google Gemini initialization failed: {e}")
    
    @property
    def model(self):
        """Get the current active model, skipping rate-limited ones"""
        if not self.models:
            return None
        
        # Find a non-rate-limited model
        for i in range(len(self.models)):
            idx = (self.current_model_index + i) % len(self.models)
            if not self.models[idx]['rate_limited']:
                return self.models[idx]['model']
        
        # All rate limited - reset and try first
        for m in self.models:
            m['rate_limited'] = False
        return self.models[0]['model'] if self.models else None
    
    def mark_current_model_rate_limited(self):
        """Mark the current model as rate limited and switch to next"""
        if self.models:
            self.models[self.current_model_index]['rate_limited'] = True
            old_name = self.models[self.current_model_index]['name']
            self.current_model_index = (self.current_model_index + 1) % len(self.models)
            new_name = self.models[self.current_model_index]['name']
            print(f"Switching from {old_name} to {new_name} due to rate limit")

    async def chat(self, message: str, document_id: Optional[str] = None, knowledge_base: Optional[str] = None, module_id: Optional[str] = None, user: Any = None, token: str = None) -> Dict[str, Any]:
        """
        Main chat method: Retrieve context -> Generate Answer
        Supports text responses and diagram/image generation
        """
        # 1. Retrieve context
        context = self.retrieve_documents(message, document_id=document_id, knowledge_base=knowledge_base, module_id=module_id, user=user, token=token)
        
        # 2. Check if this is an image/diagram request
        if image_service.is_image_request(message):
            context_text = "\n\n".join([chunk['chunk_text'] for chunk in context]) if context else ""
            
            # Try to generate a Mermaid diagram first
            diagram = image_service.generate_mermaid_diagram(message, context_text)
            if diagram:
                # Format the response with the diagram
                answer = f"""Here's a diagram based on your request:

```mermaid
{diagram['code']}
```

*{diagram['description']}*

You can copy the Mermaid code above and paste it into any Mermaid-compatible viewer to see the diagram."""
                return {
                    "response": answer,
                    "sources": context,
                    "diagram": diagram
                }
        
        # 3. Generate text answer
        answer = self.generate_answer(message, context)
        
        return {
            "response": answer,
            "sources": context
        }

    def retrieve_documents(self, query: str, match_threshold: float = 0.5, match_count: int = 5, document_id: Optional[str] = None, module_id: Optional[str] = None, user: Any = None, token: str = None, knowledge_base: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Retrieve relevant document chunks based on query similarity.
        """
        if not self.supabase:
            print("RAG Service: Supabase not connected.")
            return self._get_mock_context(query)
            
        try:
            # Create ephemeral client with user token if provided (for RLS)
            client = self.supabase
            if token:
                try:
                    from supabase import create_client
                    client = create_client(settings.supabase_url, settings.supabase_anon_key)
                    client.postgrest.auth(token)
                except Exception as e:
                    print(f"Failed to create authenticated client: {e}")
                    client = self.supabase

            # 1. Generate embedding for user query
            query_embedding = embedding_service.generate_query_embedding(query)
            
            # Determine candidate chunks
            chunks = []
            
            if document_id:
                 # Single document context
                 chunks_response = client.table("chunks").select("id, chunk_text, embedding").eq("document_id", document_id).execute()
                 chunks = chunks_response.data
            
            elif module_id:
                 # Module context
                 docs_res = client.table("documents").select("id").eq("module_id", module_id).execute()
                 doc_ids = [d['id'] for d in docs_res.data]
                 
                 if doc_ids:
                     chunks_response = client.table("chunks").select("id, chunk_text, embedding").in_("document_id", doc_ids).execute()
                     chunks = chunks_response.data
                 else:
                     chunks = []

            elif knowledge_base:
                 # Legacy Knowledge Base context
                 try:
                     docs_res = client.table("documents").select("id").filter("metadata->>knowledge_base", "eq", knowledge_base).execute()
                     doc_ids = [d['id'] for d in docs_res.data]
                 except Exception as e:
                     print(f"Error filtering by knowledge_base: {e}")
                     doc_ids = []
                 
                 if doc_ids:
                     chunks_response = client.table("chunks").select("id, chunk_text, embedding").in_("document_id", doc_ids).execute()
                     chunks = chunks_response.data
                 else:
                     chunks = []
            
            # If we have local candidates (Single Doc or Module or KB), use Local Vector Search
            if document_id or module_id or knowledge_base:
                 scored_chunks = []
                 q_vec = np.array(query_embedding)
                 query_norm = np.linalg.norm(q_vec)
                 
                 for chunk in chunks:
                     # Parse embedding string if necessary
                     emb_data = chunk['embedding']
                     if isinstance(emb_data, str):
                         import json
                         emb_data = json.loads(emb_data)
                         
                     c_vec = np.array(emb_data)
                     chunk_norm = np.linalg.norm(c_vec)
                     
                     if chunk_norm == 0 or query_norm == 0:
                         continue
                         
                     similarity = np.dot(q_vec, c_vec) / (query_norm * chunk_norm)
                     
                     if similarity > match_threshold:
                         scored_chunks.append({
                             "id": chunk["id"],
                             "chunk_text": chunk["chunk_text"],
                             "similarity": float(similarity)
                         })
                 
                 # Sort by similarity desc
                 scored_chunks.sort(key=lambda x: x["similarity"], reverse=True)
                 return scored_chunks[:match_count]

            # 2. Global Search via RPC (if no specific context)
            response = client.rpc(
                "match_documents",
                {
                    "query_embedding": query_embedding,
                    "match_threshold": match_threshold,
                    "match_count": match_count
                }
            ).execute()
            
            return response.data
            
        except Exception as e:
            print(f"RAG Service: Error retrieving documents: {e}")
            import traceback
            traceback.print_exc()
            return []

    def _get_mock_context(self, query: str) -> List[Dict[str, Any]]:
        """Return mock context for demonstration when DB is unavailable"""
        print("DEBUG: Generating mock context for RAG")
        # specific mock responses based on keywords
        if "requirement" in query.lower() or "project" in query.lower():
            return [{
                "id": "mock-chunk-1",
                "chunk_text": "The project aims to build a RAG-based chatbot using FastAPI and Next.js. Key requirements include document upload, text extraction, and vector search compatibility.",
                "similarity": 0.9
            }]
        elif "tech" in query.lower() or "stack" in query.lower():
             return [{
                "id": "mock-chunk-2",
                "chunk_text": "The technology stack consists of Python (FastAPI) for the backend, Next.js for the frontend, and Supabase for the database and vector storage.",
                "similarity": 0.88
            }]
        
        # Generic fallback
        return [{
            "id": "mock-chunk-generic",
            "chunk_text": "ChatDoc is an intelligent document analysis platform. It allows users to upload PDF and DOCX files and chat with them using AI.",
            "similarity": 0.75
        }]

    def generate_answer(self, query: str, context_chunks: List[Dict[str, Any]]) -> str:
        """
        Generate an answer using Gemini based on the retrieved context.
        """
        if not self.model:
            return "I apologize, but I am unable to generate a response at this time (LLM not configured)."

        # 1. Prepare Context
        if context_chunks:
            context_text = "\n\n".join([chunk['chunk_text'] for chunk in context_chunks])
        else:
            context_text = "No specific document context found."

        # 2. Construct Prompt
        prompt = f"""You are an intelligent and versatile AI assistant for a document analysis platform called ChatDoc.
Your role is to help users understand, analyze, and work with their documents in any way they need.

CAPABILITIES - You CAN and SHOULD:
1. **Answer Questions**: Provide detailed, accurate answers based on the document content.
2. **Generate Content**: Create quizzes (QCM/MCQ), flashcards, summaries, study guides, outlines, and any other educational content based on the documents.
3. **Analyze & Explain**: Break down complex topics, explain concepts, compare information, and provide insights.
4. **Transform Content**: Reformat information into tables, bullet points, numbered lists, or any structured format.
5. **Create Practice Materials**: Generate test questions, practice problems, review questions with answers.
6. **Summarize**: Provide executive summaries, key takeaways, or condensed versions of content.

INSTRUCTIONS:
- If the user asks for a quiz, QCM, multiple choice questions, or similar, CREATE them based on the document content.
- If the user asks for a summary, flashcards, or study materials, GENERATE them.
- Use the document context to ensure accuracy. If creating questions, base them on actual content.
- Be creative and helpful - your goal is to maximize the user's learning and productivity.
- Use markdown formatting for better readability (headers, bullet points, bold, code blocks, tables).
- For quizzes/QCMs, format them clearly with questions, options (A, B, C, D), and provide answers at the end.

CONTEXT FROM DOCUMENTS:
{context_text}

USER REQUEST: {query}

RESPONSE:"""

        # 3. Generate Content with retry logic and model fallback
        max_retries = 5  # More retries since we have multiple models
        base_delay = 1
        models_tried = 0
        
        for attempt in range(max_retries):
            try:
                # Rate limiting
                self.rate_limiter.wait_if_needed()
                
                current_model = self.model
                if not current_model:
                    return "❌ No AI models available. Please check your API configuration."
                
                response = current_model.generate_content(prompt)
                return response.text
                
            except Exception as e:
                error_str = str(e).lower()
                
                # Check for rate limit errors
                is_rate_limit = 'rate' in error_str or 'quota' in error_str or '429' in error_str or 'resource_exhausted' in error_str
                
                if is_rate_limit:
                    # Mark current model as rate limited and try next
                    self.mark_current_model_rate_limited()
                    models_tried += 1
                    
                    if models_tried < len(self.models):
                        print(f"Rate limit hit. Trying fallback model... (model {models_tried + 1}/{len(self.models)})")
                        time.sleep(base_delay)
                        continue
                    else:
                        # All models exhausted
                        return """⚠️ **Rate Limit Reached on All Models**

All available AI models are temporarily at capacity.

**What you can do:**
1. Wait 2-3 minutes and try again
2. Upgrade to a paid API plan for higher limits
3. Try shorter, simpler queries

*Tried {} different models. Please wait a moment and try again.*""".format(len(self.models))
                
                print(f"RAG Service: Error generating answer: {e}")
                import traceback
                traceback.print_exc()
                
                if attempt < max_retries - 1:
                    time.sleep(base_delay)
                    continue
                    
                return f"❌ Sorry, I encountered an error while generating a response. Please try again. (Error: {str(e)[:100]})"
        
        return "❌ Failed to generate response after multiple attempts. Please try again later."

# Global RAG service instance
rag_service = RAGService()
