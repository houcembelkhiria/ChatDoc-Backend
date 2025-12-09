"""
Run the ChatDoc API server
"""

if __name__ == "__main__":
    import uvicorn
    import sys
    sys.stdout.reconfigure(line_buffering=True)
    from app.config import settings
    
    uvicorn.run(
        "app.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.debug
    )
