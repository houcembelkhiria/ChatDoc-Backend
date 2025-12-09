from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.routers import summarize, ner, upload, chat, documents, scrape

# Create FastAPI app
app = FastAPI(
    title="ChatDoc API",
    description="NLP Platform with Document Processing and RAG Chatbot",
    version="1.0.0",
    debug=settings.debug
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(upload.router)
app.include_router(documents.router)
app.include_router(scrape.router)
app.include_router(chat.router)
app.include_router(summarize.router)
app.include_router(ner.router)

from app.routers import modules
app.include_router(modules.router)


@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "message": "ChatDoc API is running",
        "version": "1.0.0",
        "status": "healthy"
    }


@app.get("/health")
async def health_check():
    """Detailed health check"""
    return {
        "status": "healthy",
        "environment": settings.environment,
        "models": {
            "summarization": settings.summarization_model,
            "ner": settings.ner_model,
            "embeddings": settings.embedding_model
        }
    }


if __name__ == "__main__":
    import uvicorn
    import sys
    import os
    
    # Add parent directory to path to support running from app directory
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    
    uvicorn.run(
        "app.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.debug
    )
