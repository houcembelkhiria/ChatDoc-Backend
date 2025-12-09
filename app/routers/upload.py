from fastapi import APIRouter, UploadFile, File, HTTPException, Depends, Form
from typing import Optional
from app.services.file_service import file_service
from app.models.schemas import UploadResponse
from app.dependencies import get_current_user
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

security = HTTPBearer()

router = APIRouter(prefix="/api/upload", tags=["Documents"])


@router.post("", response_model=UploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    knowledge_base: Optional[str] = Form(None),
    module_id: Optional[str] = Form(None),
    user = Depends(get_current_user),
    token: HTTPAuthorizationCredentials = Depends(security)
):
    """
    Upload a document (PDF, DOCX, TXT). Requires Authentication.
    """
    try:
        # Validate file type
        allowed_types = ["application/pdf", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "text/plain"]
        if file.content_type not in allowed_types and not file.filename.endswith(('.pdf', '.docx', '.txt')):
            raise HTTPException(status_code=400, detail="Invalid file type. Only PDF, DOCX, and TXT are allowed.")
            
        # Process file with user context
        metadata = {"knowledge_base": knowledge_base} if knowledge_base else {}
        document = await file_service.process_upload(file, token=token.credentials, metadata=metadata, module_id=module_id)
        
        return UploadResponse(
            document_id=document.get("id"),
            filename=document.get("filename"),
            status="success",
            message="File uploaded and processed successfully",
            chunks_created=document.get("chunks_count", 0)
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")
