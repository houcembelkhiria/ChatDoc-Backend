from datetime import datetime
import os
from fastapi import UploadFile
from supabase import create_client, Client
from app.config import settings
from app.utils.text_extraction import extract_text_from_file


class FileService:
    """Service for handling file uploads and processing"""
    
    def __init__(self):
        try:
            self.supabase: Client = create_client(
                settings.supabase_url,
                settings.supabase_service_key
            )
        except Exception as e:
            print(f"Supabase client initialization failed: {e}")
            self.supabase = None
            
    async def process_upload(self, file: UploadFile, token: str = None, metadata: dict = None, module_id: str = None):
        """
        Process uploaded file:
        1. Read content
        2. Upload to Supabase Storage
        3. Extract text
        4. Save metadata to database
        """
        try:
            # Read file content
            await file.seek(0)
            content = await file.read()
            filename = file.filename
            file_type = file.content_type
            
            debug_msg = f"DEBUG: Processing file: {filename}, Type: {file_type}, Size: {len(content)} bytes"
            print(debug_msg)
            
            # Extract text
            text_content = extract_text_from_file(content, file_type, filename)
            
            print(f"DEBUG: Extracted text length: {len(text_content) if text_content else 0}")
            
            if not text_content:
                raise ValueError("Could not extract text from file")
            
            # Upload to Supabase Storage (if configured)
            file_path = f"uploads/{int(datetime.now().timestamp())}_{filename}"
            # self.upload_to_storage(file_path, content)
            
            # Save to database
            final_metadata = {"size": len(content)}
            if metadata:
                final_metadata.update(metadata)

            document_data = {
                "filename": filename,
                "file_path": file_path,
                "file_type": file_type,
                "text_content": text_content,
                "metadata": final_metadata
            }
            if module_id:
                document_data["module_id"] = module_id
            
            # If we have a token, we should get the user_id from it to set in the DB row.
            # However, with Supabase RLS, if we just insert using the authenticated client, 
            # Supabase will automatically assign the owner if the table has a default for user_id (auth.uid()) 
            # OR we can explicitly extract it here.
            # Ideally the table definition has "user_id UUID DEFAULT auth.uid()".
            
            user_id = None
            if token:
                 from supabase import create_client
                 try: 
                     temp_client = create_client(settings.supabase_url, settings.supabase_anon_key)
                     user = temp_client.auth.get_user(token)
                     if user and user.user:
                         user_id = user.user.id
                         document_data["user_id"] = user_id
                 except: 
                     pass
            
            document_id = None
            supabase_success = False
            
            if self.supabase:
                try:
                    # RLS Client Setup
                    client = self.supabase
                    if token:
                        from supabase import create_client
                        try:
                            client = create_client(settings.supabase_url, settings.supabase_anon_key)
                            client.postgrest.auth(token)
                        except Exception as e:
                            print(f"Failed to create authenticated client for upload: {e}")
                            client = self.supabase

                    print("DEBUG: Attempting to insert document into Supabase...")
                    data = client.table("documents").insert(document_data).execute()
                    # Check if data or data.data is valid
                    if data.data:
                        document_record = data.data[0]
                        document_id = document_record["id"]
                        supabase_success = True
                        print(f"DEBUG: Document inserted successfully: {document_id}")
                    else:
                        print("WARNING: Supabase insert returned empty data.")
                except Exception as e:
                    print(f"WARNING: Supabase insert failed: {e}")
                    print("Falling back to mock mode for document storage.")
            
            if not supabase_success:
                # Mock response if Supabase not configured or failed
                document_id = "mock-uuid-1234"
                document_data["id"] = document_id
                document_data["upload_date"] = datetime.now()
            
            # Process chunks and embeddings
            from app.utils.chunking import split_text_into_chunks
            from app.services.embedding_service import embedding_service
            
            chunks = split_text_into_chunks(text_content)
            embeddings = embedding_service.generate_embeddings(chunks)
            
            # Save chunks to database
            chunks_data = []
            for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
                chunks_data.append({
                    "document_id": document_id,
                    "chunk_text": chunk,
                    "chunk_order": i,
                    "embedding": embedding
                })
                
            if self.supabase and chunks_data and supabase_success:
                try:
                    # Reuse client from above if possible or use self.supabase (chunks inherit RLS?)
                    # Ideally we use the same authenticated client
                    client.table("chunks").insert(chunks_data).execute()
                    print(f"DEBUG: Inserted {len(chunks_data)} chunks to Supabase.")
                except Exception as e:
                    print(f"WARNING: Chunk insert failed: {e}")
                
            if self.supabase and supabase_success:
                return document_record
            else:
                document_data["chunks_count"] = len(chunks)
                # Ensure date is serialized for JSON response
                if isinstance(document_data.get("upload_date"), datetime):
                    document_data["upload_date"] = document_data["upload_date"].isoformat()
                return document_data
                
        except Exception as e:
            import traceback
            error_trace = traceback.format_exc()
            print(f"Error processing upload: {e}\n{error_trace}")
            raise ValueError(f"Processing failed: {str(e)}")

    async def create_document_from_text(self, filename: str, text_content: str, token: str = None, metadata: dict = None, module_id: str = None):
        """
        Create a document entry from raw text (e.g., scraped content).
        """
        try:
            file_type = "text/plain"
            file_path = f"scraped/{int(datetime.now().timestamp())}_{filename}"
            final_metadata = {"size": len(text_content)}
            if metadata:
                final_metadata.update(metadata)

            document_data = {
                "filename": filename,
                "file_path": file_path,
                "file_type": file_type,
                "text_content": text_content,
                "metadata": final_metadata
            }
            
            # Add module_id if provided
            if module_id:
                document_data["module_id"] = module_id
            
            # Auth / User ID handling
            user_id = None
            if token:
                 from supabase import create_client
                 try: 
                     temp_client = create_client(settings.supabase_url, settings.supabase_anon_key)
                     user = temp_client.auth.get_user(token)
                     if user and user.user:
                         user_id = user.user.id
                         document_data["user_id"] = user_id
                 except: 
                     pass

            document_id = None
            supabase_success = False

            if self.supabase:
                try:
                    # RLS Client Setup
                    client = self.supabase
                    if token:
                        from supabase import create_client
                        try:
                            client = create_client(settings.supabase_url, settings.supabase_anon_key)
                            client.postgrest.auth(token)
                        except Exception as e:
                            print(f"Failed to create authenticated client: {e}")
                            client = self.supabase

                    print("DEBUG: Inserting scraped document into Supabase...")
                    data = client.table("documents").insert(document_data).execute()
                    if data.data:
                        document_record = data.data[0]
                        document_id = document_record["id"]
                        supabase_success = True
                    else:
                        print("WARNING: Supabase insert return empty.")
                except Exception as e:
                    print(f"WARNING: Supabase insert failed: {e}")
            
            if not supabase_success:
                 # Fallback/Mock
                 document_id = f"mock-scraped-{int(datetime.now().timestamp())}"
                 document_data["id"] = document_id
                 document_data["upload_date"] = datetime.now()

            # Process chunks and embeddings
            from app.utils.chunking import split_text_into_chunks
            from app.services.embedding_service import embedding_service
            
            chunks = split_text_into_chunks(text_content)
            embeddings = embedding_service.generate_embeddings(chunks)
            
            chunks_data = []
            for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
                chunks_data.append({
                    "document_id": document_id,
                    "chunk_text": chunk,
                    "chunk_order": i,
                    "embedding": embedding
                })
                
            if self.supabase and chunks_data and supabase_success:
                try:
                    client.table("chunks").insert(chunks_data).execute()
                except Exception as e:
                    print(f"WARNING: Chunk insert failed: {e}")

            if self.supabase and supabase_success:
                return document_record
            else:
                return document_data

        except Exception as e:
            print(f"Error creating document from text: {e}")
            raise ValueError(f"Creation failed: {str(e)}")

    def upload_to_storage(self, path: str, content: bytes, token: str = None):
        """Upload file to Supabase Storage"""
        if self.supabase:
            try:
                bucket_name = "documents"
                self.supabase.storage.from_(bucket_name).upload(path, content)
            except Exception as e:
                print(f"Storage upload failed: {e}")

    def get_all_documents(self, token: str = None):
        """Get all documents from Supabase"""
        if self.supabase:
            try:
                client = self.supabase
                if token:
                    from supabase import create_client
                    try:
                         client = create_client(settings.supabase_url, settings.supabase_anon_key)
                         client.postgrest.auth(token)
                    except Exception:
                         pass

                # Select fields to display in list (exclude big text_content)
                response = client.table("documents").select("id, filename, file_type, upload_date, metadata").order("upload_date", desc=True).execute()
                docs = response.data
                if docs is not None:
                     return docs
            except Exception as e:
                print(f"Error fetching documents: {e}")
        
        # Return mock data ONLY if Supabase is explicitly unavailable (None) or errored
        # If response was empty list [], it means 0 documents, so returning mock documents is confusing if we have a real DB connected.
        # But for 'setup' verification, maybe empty list is fine.
        # Let's check: user wants "setup connection".
        if self.supabase:
            return []
            
        print("Returning mock documents (Supabase unavailable).")
        return [
            {
                "id": "mock-1", 
                "filename": "Project_Requirements.pdf", 
                "file_type": "application/pdf", 
                "upload_date": datetime.now().isoformat(), 
                "metadata": {"size": 2048576}
            },
            {
                "id": "mock-2", 
                "filename": "Meeting_Notes_2024.docx", 
                "file_type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document", 
                "upload_date": datetime.now().isoformat(), 
                "metadata": {"size": 10240}
            }
        ]

    def delete_document(self, document_id: str, token: str = None):
        """Delete document and its chunks"""
        if self.supabase:
            try:
                client = self.supabase
                if token:
                    from supabase import create_client
                    try:
                         client = create_client(settings.supabase_url, settings.supabase_anon_key)
                         client.postgrest.auth(token)
                    except Exception:
                         pass
                
                # Cascade delete should handle chunks if configured
                client.table("documents").delete().eq("id", document_id).execute()
                return True
            except Exception as e:
                print(f"Error deleting document: {e}")
                return False
        return True

    def get_document_by_id(self, document_id: str, token: str = None):
        """Get document details by ID"""
        if self.supabase:
            try:
                # Only try to fetch from DB if not a known mock ID
                if not document_id.startswith("mock-"):
                    client = self.supabase
                    if token:
                        from supabase import create_client
                        try:
                             client = create_client(settings.supabase_url, settings.supabase_anon_key)
                             client.postgrest.auth(token)
                        except Exception:
                             pass
                    response = client.table("documents").select("*").eq("id", document_id).single().execute()
                    if response.data:
                        return response.data
            except Exception as e:
                print(f"Error fetching document {document_id}: {e}")
        
        # Mock data fallback
        if document_id.startswith("mock-"):
            return {
                "id": document_id,
                "filename": f"Mock Document {document_id[-1] if document_id[-1].isdigit() else 'Detail'}.pdf",
                "file_type": "application/pdf",
                "upload_date": datetime.now().isoformat(),
                "text_content": "This is the full text content of the mock document. It contains important information about the project requirements, timelines, and deliverables.\n\nSection 1: Overview\nThe project aims to build a RAG-based chatbot using FastAPI and Next.js.\n\nSection 2: Architecture\n- Backend: Python/FastAPI\n- Frontend: React/Next.js\n- Database: Supabase\n- AI: Google Gemini",
                "summary": "This document outlines the project requirements for the ChatDoc application. Key components include a FastAPI backend, Next.js frontend, and Supabase integration. It highlights the use of RAG architecture with Google Gemini for intelligent answers.",
                "metadata": {"size": 1024}
            }
        return None


# Global file service instance
file_service = FileService()
