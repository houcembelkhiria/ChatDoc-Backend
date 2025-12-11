from typing import List, Dict, Any, Optional
from supabase import create_client, Client
import numpy as np
from app.config import settings
from app.services.embedding_service import embedding_service
from app.services.image_service import image_service
from app.services.ollama_service import get_ollama_service, OllamaServiceSync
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
    
    # Lightweight models for limited resources (prioritized)
    LIGHTWEIGHT_MODELS = [
        'phi3:mini',        # 2.3GB - Best quality/size ratio
        'llama3.2:1b',      # 1.3GB - Very fast
        'qwen2.5:1.5b',     # 1.1GB - Multilingual
        'gemma2:2b',        # 1.6GB - Google's lightweight model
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
            
        # Initialize Ollama (Self-hosted LLM)
        self.ollama_service: OllamaServiceSync = None
        self.ollama_available = False
        
        try:
            self.ollama_service = get_ollama_service(
                base_url=settings.ollama_base_url,
                model=settings.ollama_model
            )
            
            # Check if Ollama is available
            if self.ollama_service.is_available():
                self.ollama_available = True
                available_models = self.ollama_service.list_models()
                print(f"RAG Service: Ollama connected. Available models: {available_models}")
                print(f"RAG Service: Using model: {settings.ollama_model}")
            else:
                print("RAG Service: Ollama server not available. Will retry on first request.")
                
        except Exception as e:
            print(f"RAG Service: Ollama initialization failed: {e}")
            print("RAG Service: Make sure Ollama is running (docker-compose up ollama)")
    
    @property
    def model(self):
        """Get the Ollama service (for compatibility)"""
        return self.ollama_service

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
        Generate an answer using Ollama based on the retrieved context.
        """
        # Check if Ollama is available, try to reconnect if not
        if not self.ollama_available and self.ollama_service:
            self.ollama_available = self.ollama_service.is_available()
        
        if not self.ollama_service or not self.ollama_available:
            return """❌ **LLM Not Available**

The Ollama server is not running. Please start it with:
```
docker-compose up ollama
```
Or run `ollama serve` if installed locally."""

        # 1. Prepare Context (limit to top 3 chunks, max 2500 chars for balance)
        if context_chunks:
            top_chunks = context_chunks[:3]  # Only top 3 most relevant
            context_text = "\n\n".join([chunk['chunk_text'] for chunk in top_chunks])
            if len(context_text) > 2500:
                context_text = context_text[:2500] + "..."
        else:
            context_text = "No document context found."

        # 2. Construct Prompt (balanced for quality and speed)
        system_prompt = """You are ChatDoc, an AI assistant for document analysis.
Answer questions accurately based on the provided context.
Create quizzes, summaries, or flashcards when asked.
Use markdown formatting. Be helpful and thorough."""

        user_prompt = f"""Document Context:
{context_text}

User Question: {query}

Answer:"""

        # 3. Generate Content with retry logic
        max_retries = 3
        base_delay = 1
        
        for attempt in range(max_retries):
            try:
                # Rate limiting (local LLM, but prevents overload)
                self.rate_limiter.wait_if_needed()
                
                response = self.ollama_service.generate_content(
                    prompt=user_prompt,
                    system_prompt=system_prompt
                )
                return response
                
            except TimeoutError:
                if attempt < max_retries - 1:
                    print(f"Ollama timeout, retrying... ({attempt + 1}/{max_retries})")
                    time.sleep(base_delay * (attempt + 1))
                    continue
                return "⚠️ Response took too long. Try a simpler question or check if Ollama is overloaded."
                
            except ConnectionError:
                self.ollama_available = False
                return """❌ **Lost Connection to Ollama**

The Ollama server is not responding. Please check:
1. Is Docker running? `docker ps`
2. Is Ollama container up? `docker-compose up ollama`"""
                
            except Exception as e:
                print(f"RAG Service: Error generating answer: {e}")
                import traceback
                traceback.print_exc()
                
                if attempt < max_retries - 1:
                    time.sleep(base_delay)
                    continue
                    
                return f"❌ Error generating response: {str(e)[:100]}"
        
        return "❌ Failed to generate response after multiple attempts."

# Global RAG service instance
rag_service = RAGService()

