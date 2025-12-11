from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Application configuration settings"""
    
    # Supabase
    supabase_url: str
    supabase_anon_key: str
    supabase_service_key: str
    
    # Google Gemini (legacy - optional)
    google_api_key: Optional[str] = None
    
    # Ollama (Self-hosted LLM)
    ollama_base_url: str = "http://ollama:11434"
    ollama_model: str = "phi3:mini"  # Lightweight model for limited resources
    
    # Application
    environment: str = "development"
    debug: bool = True
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    
    # NLP Models
    summarization_model: str = "t5-small"
    ner_model: str = "en_core_web_sm"
    embedding_model: str = "all-MiniLM-L6-v2"
    
    # Chunking
    chunk_size: int = 500
    chunk_overlap: int = 50
    
    class Config:
        env_file = ".env"
        case_sensitive = False


# Global settings instance
settings = Settings()
