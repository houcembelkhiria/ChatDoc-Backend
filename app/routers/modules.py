from fastapi import APIRouter, HTTPException, Depends
from typing import List, Optional
from pydantic import BaseModel
from datetime import datetime
from app.dependencies import get_current_user
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from supabase import create_client
from app.config import settings

security = HTTPBearer()
router = APIRouter(prefix="/api/modules", tags=["Modules"])

# --- Models ---
class ModuleCreate(BaseModel):
    name: str
    description: Optional[str] = None
    metadata: Optional[dict] = {}

class Module(ModuleCreate):
    id: str
    user_id: str
    created_at: str

class ChatSession(BaseModel):
    id: str
    title: Optional[str]
    updated_at: str

# --- Helpers ---
def get_supabase_client(token: str):
    client = create_client(settings.supabase_url, settings.supabase_anon_key)
    client.postgrest.auth(token)
    return client

# --- Endpoints ---

@router.get("", response_model=List[Module])
async def get_modules(token: HTTPAuthorizationCredentials = Depends(security)):
    """List all modules for the current user"""
    client = get_supabase_client(token.credentials)
    res = client.table("modules").select("*").order("created_at", desc=True).execute()
    return res.data

@router.post("", response_model=Module)
async def create_module(module: ModuleCreate, token: HTTPAuthorizationCredentials = Depends(security), user = Depends(get_current_user)):
    """Create a new module"""
    client = get_supabase_client(token.credentials)
    
    # We must explicitly set user_id if RLS doesn't strict check it on insert, 
    # but RLS usually enforces auth.uid() = user_id. 
    # Best practice: Insert with user_id
    data = module.dict()
    data["user_id"] = user.id
    
    res = client.table("modules").insert(data).execute()
    if not res.data:
        raise HTTPException(status_code=500, detail="Failed to create module")
    return res.data[0]

@router.delete("/{module_id}")
async def delete_module(module_id: str, token: HTTPAuthorizationCredentials = Depends(security)):
    """Delete a module"""
    client = get_supabase_client(token.credentials)
    res = client.table("modules").delete().eq("id", module_id).execute()
    if not res.data:
        raise HTTPException(status_code=404, detail="Module not found or not authorized")
    return {"status": "success", "message": "Module deleted"}

@router.get("/{module_id}/sessions", response_model=List[ChatSession])
async def get_module_sessions(module_id: str, token: HTTPAuthorizationCredentials = Depends(security)):
    """Get chat history sessions for a module"""
    client = get_supabase_client(token.credentials)
    res = client.table("chat_sessions").select("*").eq("module_id", module_id).order("updated_at", desc=True).execute()
    return res.data

@router.get("/{module_id}/documents")
async def get_module_documents(module_id: str, token: HTTPAuthorizationCredentials = Depends(security)):
    """Get documents associated with a module"""
    client = get_supabase_client(token.credentials)
    res = client.table("documents").select("*").eq("module_id", module_id).execute()
    return res.data

class SessionCreate(BaseModel):
    title: Optional[str] = "New Chat"

@router.post("/{module_id}/sessions", response_model=ChatSession)
async def create_session(module_id: str, session: SessionCreate, token: HTTPAuthorizationCredentials = Depends(security), user = Depends(get_current_user)):
    """Create a new chat session for a module"""
    client = get_supabase_client(token.credentials)
    from datetime import datetime
    data = {
        "module_id": module_id,
        "user_id": user.id,
        "title": session.title,
        "updated_at": datetime.utcnow().isoformat()
    }
    res = client.table("chat_sessions").insert(data).execute()
    if not res.data:
        raise HTTPException(status_code=500, detail="Failed to create session")
    return res.data[0]

@router.delete("/{module_id}/sessions/{session_id}")
async def delete_session(module_id: str, session_id: str, token: HTTPAuthorizationCredentials = Depends(security)):
    """Delete a chat session"""
    client = get_supabase_client(token.credentials)
    res = client.table("chat_sessions").delete().eq("id", session_id).eq("module_id", module_id).execute()
    if not res.data:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"status": "success", "message": "Session deleted"}

class SessionUpdate(BaseModel):
    title: str

@router.patch("/{module_id}/sessions/{session_id}", response_model=ChatSession)
async def update_session(module_id: str, session_id: str, update: SessionUpdate, token: HTTPAuthorizationCredentials = Depends(security)):
    """Update a chat session title"""
    client = get_supabase_client(token.credentials)
    from datetime import datetime
    res = client.table("chat_sessions").update({
        "title": update.title,
        "updated_at": datetime.utcnow().isoformat()
    }).eq("id", session_id).eq("module_id", module_id).execute()
    if not res.data:
        raise HTTPException(status_code=404, detail="Session not found")
    return res.data[0]
