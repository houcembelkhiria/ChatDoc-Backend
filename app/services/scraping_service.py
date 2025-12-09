import httpx
from bs4 import BeautifulSoup
from app.services.file_service import file_service
from typing import Optional, List, Set
from urllib.parse import urljoin, urlparse
import asyncio
import re

class ScrapingService:
    """Service for scraping content from URLs with crawling support"""

    def __init__(self):
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        }

    async def scrape_url(self, url: str, token: str = None, module_id: Optional[str] = None, 
                         scrape_linked: bool = False, max_links: int = 5):
        """
        Scrape content from a URL using crawling for efficiency.
        
        Args:
            url: The URL to scrape
            token: Auth token
            module_id: Module to associate document with
            scrape_linked: If True, also scrape linked pages from the same domain
            max_links: Maximum number of linked pages to scrape (depth-1 crawl)
        """
        try:
            print(f"Scraping URL: {url} for module: {module_id}")
            
            # Scrape the main page
            result = await self._scrape_single_url(url, token, module_id)
            
            # If scrape_linked is enabled, crawl linked pages
            if scrape_linked and max_links > 0:
                print(f"Crawling up to {max_links} linked pages...")
                linked_results = await self._crawl_linked_pages(url, token, module_id, max_links)
                result['linked_pages'] = linked_results
                result['total_pages_scraped'] = 1 + len([r for r in linked_results if r['status'] == 'success'])
            
            return result

        except Exception as e:
            print(f"Error scraping URL: {e}")
            raise Exception(f"Failed to scrape URL: {str(e)}")

    async def _scrape_single_url(self, url: str, token: str = None, module_id: Optional[str] = None):
        """Scrape a single URL and save as document"""
        text_clean, title, _ = await self._fetch_page(url)
        
        if not text_clean or len(text_clean.strip()) < 50:
            raise ValueError("No meaningful text content found at URL")

        # Create filename from title
        safe_title = self._sanitize_filename(title or 'page')
        filename = f"web_scrape_{safe_title}.txt"
        
        # Save to database
        return await file_service.create_document_from_text(
            filename=filename,
            text_content=text_clean,
            token=token,
            metadata={"source": "web_scrape", "url": url, "title": title},
            module_id=module_id
        )

    async def _crawl_linked_pages(self, base_url: str, token: str, module_id: str, max_links: int) -> List[dict]:
        """Crawl and scrape linked pages using BFS approach"""
        results = []
        scraped_urls: Set[str] = {base_url}
        base_domain = urlparse(base_url).netloc
        
        # Get links from base page
        _, _, links = await self._fetch_page(base_url)
        
        # Filter and prioritize links
        valid_links = self._filter_and_prioritize_links(links, base_url, base_domain, scraped_urls)
        
        # Scrape links concurrently (batch of 3 at a time for efficiency)
        batch_size = 3
        for i in range(0, min(len(valid_links), max_links), batch_size):
            batch = valid_links[i:i + batch_size]
            
            tasks = [self._try_scrape_url(link, token, module_id, scraped_urls) for link in batch]
            batch_results = await asyncio.gather(*tasks, return_exceptions=True)
            
            for link, result in zip(batch, batch_results):
                if isinstance(result, Exception):
                    results.append({"url": link, "status": "error", "error": str(result)})
                else:
                    results.append(result)
                scraped_urls.add(link)
            
            # Small delay between batches to be polite
            if i + batch_size < min(len(valid_links), max_links):
                await asyncio.sleep(0.5)
        
        return results

    async def _try_scrape_url(self, url: str, token: str, module_id: str, scraped_urls: Set[str]) -> dict:
        """Try to scrape a single URL, return result dict"""
        try:
            result = await self._scrape_single_url(url, token, module_id)
            return {"url": url, "status": "success", "document_id": result.get("id"), "title": result.get("filename")}
        except Exception as e:
            return {"url": url, "status": "error", "error": str(e)}

    def _filter_and_prioritize_links(self, links: List[str], base_url: str, base_domain: str, 
                                      scraped_urls: Set[str]) -> List[str]:
        """Filter links to same domain and prioritize content-rich pages"""
        valid_links = []
        seen = set()
        
        # Patterns to skip
        skip_patterns = [
            r'/login', r'/logout', r'/signin', r'/signup', r'/register',
            r'/cart', r'/checkout', r'/account', r'/profile',
            r'\.(pdf|zip|tar|gz|exe|dmg|pkg|deb|rpm)$',
            r'\.(jpg|jpeg|png|gif|svg|ico|webp)$',
            r'\.(css|js|json|xml)$',
            r'#', r'javascript:', r'mailto:', r'tel:',
        ]
        
        # Patterns to prioritize (content-rich pages)
        priority_patterns = [
            r'/docs?/', r'/guide/', r'/tutorial/', r'/article/',
            r'/chapter/', r'/section/', r'/reference/', r'/manual/',
            r'/learn/', r'/how-to/', r'/getting-started/',
        ]
        
        priority_links = []
        normal_links = []
        
        for link in links:
            # Skip already scraped
            if link in scraped_urls or link in seen:
                continue
            
            # Parse and validate
            parsed = urlparse(link)
            if parsed.netloc != base_domain:
                continue
            
            # Skip non-http
            if parsed.scheme not in ('http', 'https', ''):
                continue
            
            # Check skip patterns
            skip = False
            for pattern in skip_patterns:
                if re.search(pattern, link, re.IGNORECASE):
                    skip = True
                    break
            if skip:
                continue
            
            seen.add(link)
            
            # Check if priority
            is_priority = any(re.search(p, link, re.IGNORECASE) for p in priority_patterns)
            if is_priority:
                priority_links.append(link)
            else:
                normal_links.append(link)
        
        # Return priority links first, then normal
        return priority_links + normal_links

    async def _fetch_page(self, url: str) -> tuple[str, str, List[str]]:
        """Fetch a page and extract text, title, and links"""
        async with httpx.AsyncClient(follow_redirects=True, timeout=30.0, headers=self.headers) as client:
            response = await client.get(url)
            response.raise_for_status()
            html_content = response.text

        soup = BeautifulSoup(html_content, 'html.parser')
        title = soup.title.string.strip() if soup.title and soup.title.string else ''
        
        # Extract links before removing elements
        links = []
        for a_tag in soup.find_all('a', href=True):
            href = a_tag['href']
            if href.startswith('#') or href.startswith('javascript:'):
                continue
            full_url = urljoin(url, href)
            if full_url.startswith('http'):
                links.append(full_url)
        
        # Remove unwanted elements
        for element in soup(["script", "style", "nav", "footer", "header", "noscript", 
                            "iframe", "meta", "link", "aside", "form", "button"]):
            element.decompose()
        
        # Try to find main content
        main_content = (
            soup.find('main') or 
            soup.find('article') or 
            soup.find('div', class_=re.compile(r'content|article|post|entry', re.I)) or
            soup.find('div', id=re.compile(r'content|article|post|entry', re.I)) or
            soup.body
        )
        
        if main_content:
            text = main_content.get_text()
        else:
            text = soup.get_text()
        
        text_clean = self._clean_text(text)
        
        return text_clean, title, links

    def _clean_text(self, text: str) -> str:
        """Clean and format extracted text"""
        lines = []
        prev_empty = False
        
        for line in text.splitlines():
            line = line.strip()
            
            # Skip empty lines (but keep one)
            if not line:
                if not prev_empty:
                    lines.append('')
                    prev_empty = True
                continue
            
            prev_empty = False
            
            # Skip very short lines that look like navigation
            if len(line) < 3 and not line.isalnum():
                continue
            
            lines.append(line)
        
        text_clean = '\n'.join(lines)
        
        # Remove excessive whitespace
        text_clean = re.sub(r'\n{3,}', '\n\n', text_clean)
        text_clean = re.sub(r' {2,}', ' ', text_clean)
        
        return text_clean.strip()

    def _sanitize_filename(self, title: str) -> str:
        """Sanitize title for use as filename"""
        # Remove invalid characters
        safe = re.sub(r'[<>:"/\\|?*]', '', title)
        # Replace spaces and limit length
        safe = safe.replace(' ', '_')[:40]
        return safe or 'page'

scraping_service = ScrapingService()
