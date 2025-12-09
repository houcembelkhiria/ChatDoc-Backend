from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import List, Optional
from app.services.rag_service import rag_service
from app.dependencies import get_current_user
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from supabase import create_client
from app.config import settings
from datetime import datetime

router = APIRouter(
    prefix="/api/chat",
    tags=["Chat"],
    responses={404: {"description": "Not found"}},
)

security = HTTPBearer()

# --- Models ---
class ChatRequest(BaseModel):
    message: str
    document_id: Optional[str] = None
    module_id: Optional[str] = None
    session_id: Optional[str] = None  # If null, create new session

class Source(BaseModel):
    id: str
    chunk_text: str
    similarity: float

class ChatResponse(BaseModel):
    response: str
    sources: List[Source]
    session_id: str  # Return session ID so frontend can track it
    session_title: Optional[str] = None  # Return title if newly created

class MessageHistoryItem(BaseModel):
    id: str
    message: str
    response: str
    timestamp: str

# --- Helpers ---
def get_supabase_client(token: str):
    client = create_client(settings.supabase_url, settings.supabase_anon_key)
    client.postgrest.auth(token)
    return client

def generate_title(message: str) -> str:
    """Generate a meaningful title from the first message"""
    # Simple approach: first 50 chars, cleaned up
    title = message.strip()[:50]
    if len(message) > 50:
        title += "..."
    return title

# --- Endpoints ---

@router.post("/", response_model=ChatResponse)
async def chat_endpoint(
    request: ChatRequest,
    user = Depends(get_current_user),
    token: HTTPAuthorizationCredentials = Depends(security)
):
    """
    Chat with the document base. Requires User Authentication.
    - If session_id is null, creates a new session with auto-generated title.
    - Saves message and response to chat_history.
    """
    try:
        if not request.message.strip():
            raise HTTPException(status_code=400, detail="Message cannot be empty")

        client = get_supabase_client(token.credentials)
        session_id = request.session_id
        session_title = None
        
        # Create new session if needed
        if not session_id and request.module_id:
            title = generate_title(request.message)
            session_data = {
                "module_id": request.module_id,
                "user_id": user.id,
                "title": title,
                "updated_at": datetime.utcnow().isoformat()
            }
            res = client.table("chat_sessions").insert(session_data).execute()
            if res.data:
                session_id = res.data[0]["id"]
                session_title = title

        # Get AI response
        result = await rag_service.chat(
            request.message, 
            document_id=request.document_id,
            module_id=request.module_id,
            user=user,
            token=token.credentials
        )
        
        # Save to chat_history
        if session_id:
            history_data = {
                "session_id": session_id,
                "module_id": request.module_id,
                "user_id": user.id,
                "message": request.message,
                "response": result["response"],
                "metadata": {"sources": [s["id"] for s in result.get("sources", [])]}
            }
            try:
                client.table("chat_history").insert(history_data).execute()
                # Update session's updated_at
                client.table("chat_sessions").update({"updated_at": datetime.utcnow().isoformat()}).eq("id", session_id).execute()
            except Exception as e:
                print(f"Warning: Failed to save chat history: {e}")
        
        return ChatResponse(
            response=result["response"],
            sources=[Source(**s) for s in result["sources"]],
            session_id=session_id or "",
            session_title=session_title
        )
    except Exception as e:
        print(f"Chat Endpoint Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/sessions/{session_id}/messages", response_model=List[MessageHistoryItem])
async def get_session_messages(
    session_id: str,
    token: HTTPAuthorizationCredentials = Depends(security)
):
    """Get all messages for a chat session"""
    client = get_supabase_client(token.credentials)
    res = client.table("chat_history").select("*").eq("session_id", session_id).order("timestamp", desc=False).execute()
    return res.data
