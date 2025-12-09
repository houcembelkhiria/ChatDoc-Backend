from fastapi import APIRouter, HTTPException, Depends
from typing import List, Any
from app.services.file_service import file_service
from app.models.schemas import DocumentMetadata, DocumentDetail
from app.dependencies import get_current_user
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

security = HTTPBearer()

router = APIRouter(prefix="/api/documents", tags=["Documents"])

@router.get("", response_model=List[DocumentMetadata])
def get_documents(
    user = Depends(get_current_user),
    token: HTTPAuthorizationCredentials = Depends(security)
):
    """List all documents (Protected)"""
    return file_service.get_all_documents(token=token.credentials)

@router.get("/{document_id}", response_model=DocumentDetail)
def get_document(
    document_id: str,
    user = Depends(get_current_user),
    token: HTTPAuthorizationCredentials = Depends(security)
):
    """Get document details (Protected)"""
    document = file_service.get_document_by_id(document_id, token=token.credentials)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    return document

@router.delete("/{document_id}")
def delete_document(
    document_id: str,
    user = Depends(get_current_user),
    token: HTTPAuthorizationCredentials = Depends(security)
):
    """Delete a document (Protected)"""
    success = file_service.delete_document(document_id, token=token.credentials)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to delete document")
    return {"status": "success", "message": "Document deleted"}
