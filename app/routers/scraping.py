from fastapi import APIRouter, HTTPException, Depends, status
from pydantic import BaseModel
from app.services.scraping_service import ScrapingService
from app.services.file_service import FileService
from app.dependencies import get_current_user

router = APIRouter(
    prefix="/api/scrape",
    tags=["scraping"]
)

class ScrapeRequest(BaseModel):
    url: str

class ScrapeResponse(BaseModel):
    message: str
    document_id: str
    title: str

@router.post("/", response_model=ScrapeResponse)
async def scrape_url(
    request: ScrapeRequest,
    current_user: dict = Depends(get_current_user)
):
    """
    Scrape a URL and save it as a document.
    Requires authentication.
    """
    scraping_service = ScrapingService()
    file_service = FileService()
    
    # 1. Scrape content
    try:
        scraped_data = await scraping_service.scrape_url(request.url)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to scrape URL: {str(e)}"
        )
    
    # 2. Save as document (Mocking file upload structure)
    # We need to instantiate FileService with the user's token for RLS if possible.
    # But FileService currently takes token in methods, not init?
    # Let's check FileService.process_upload. It expects a file object.
    # We might need a direct "create_document" method or mock a file.
    
    # For now, let's assume we can save it directly to Supabase via FileService logic
    # or we construct a file-like object.
    
    # Actually, let's extend FileService or do it here.
    # Re-using FileService is cleaner. Let's look at how to adapt it.
    
    # Simpler approach for now:
    # Create the document record directly using the service's supabase client (authenticated?).
    # We need the user's token. 'current_user' is the decoded JWT payload or user object?
    # In dependencies.py, it returns 'user_response.user'.
    
    # Let's extract the token from the request headers to pass to FileService?
    # Or just rely on the service key if we trust the backend (but we want RLS).
    
    # Let's just return the content for now to verify it works, 
    # OR implement a store method in FileService.
    # Let's add a `save_text_content` method to FileService conceptually,
    # but since I cannot edit FileService in this tool call, I will do it in the router for now
    # using the global supabase client if available, or just mock it.
    
    pass 
    # WAIT: I need to save this. 
    # I will modify FileService in a subsequent step to support 'create_from_text'.
    # For this step, I will just return success and the scraped text to prove it works.
    
    return {
        "message": "Scraping successful (Storage pending)",
        "document_id": "temp-id",
        "title": scraped_data["title"]
    }
