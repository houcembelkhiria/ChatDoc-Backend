from fastapi import APIRouter, HTTPException, Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
from typing import Dict, Any, Optional

from app.services.scraping_service import scraping_service
from app.dependencies import get_current_user, security

router = APIRouter(
    prefix="/api/scrape",
    tags=["scraping"],
    responses={404: {"description": "Not found"}},
)

class ScrapeRequest(BaseModel):
    url: str
    module_id: Optional[str] = None
    scrape_linked: bool = False
    max_links: int = 5

@router.post("")
async def scrape_url(
    request: ScrapeRequest,
    user: dict = Depends(get_current_user),
    token_auth: HTTPAuthorizationCredentials = Depends(security) 
) -> Dict[str, Any]:
    """
    Scrape a URL and save it as a document in the knowledge base.
    
    - url: The URL to scrape
    - module_id: Optional module to associate the document with
    - scrape_linked: If true, also scrape linked pages from the same domain
    - max_links: Maximum number of linked pages to scrape (default 5)
    
    Requires authentication.
    """
    try:
        token = token_auth.credentials
        result = await scraping_service.scrape_url(
            request.url, 
            token=token,
            module_id=request.module_id,
            scrape_linked=request.scrape_linked,
            max_links=min(request.max_links, 10)  # Cap at 10 to prevent abuse
        )
        return result
    except Exception as e:
        print(f"Scrape endpoint error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
