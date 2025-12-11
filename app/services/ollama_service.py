"""
Ollama LLM Service for ChatDoc
Provides self-hosted LLM functionality using Ollama.
Optimized for limited resources and free deployment instances.
"""

import httpx
import asyncio
from typing import Optional, Dict, Any
import time


class OllamaService:
    """
    Service wrapper for Ollama LLM.
    Provides a simple interface for text generation using local models.
    """
    
    # Lightweight models optimized for limited resources (2-4GB RAM)
    LIGHTWEIGHT_MODELS = [
        'phi3:mini',        # 2.3GB - Best quality/size ratio
        'llama3.2:1b',      # 1.3GB - Very fast
        'qwen2.5:1.5b',     # 1.1GB - Multilingual
        'gemma2:2b',        # 1.6GB - Google's lightweight model
    ]
    
    # Standard models for better quality (8GB+ RAM)
    STANDARD_MODELS = [
        'llama3.2:latest',  # 4.7GB - Great quality
        'mistral:7b',       # 4.1GB - Excellent reasoning
        'gemma2:9b',        # 5.4GB - High quality
    ]
    
    def __init__(
        self, 
        base_url: str = "http://ollama:11434",  # Docker service name
        model: str = "phi3:mini",
        timeout: float = 120.0
    ):
        """
        Initialize Ollama service.
        
        Args:
            base_url: Ollama server URL (default uses Docker service name)
            model: Model to use for generation
            timeout: Request timeout in seconds
        """
        self.base_url = base_url
        self.model = model
        self.timeout = timeout
        self._available = None
        self._client = httpx.AsyncClient(timeout=timeout)
        
    async def __aenter__(self):
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self._client.aclose()
    
    async def is_available(self) -> bool:
        """Check if Ollama server is running and responsive."""
        try:
            response = await self._client.get(f"{self.base_url}/api/tags")
            self._available = response.status_code == 200
            return self._available
        except Exception as e:
            print(f"Ollama health check failed: {e}")
            self._available = False
            return False
    
    async def list_models(self) -> list:
        """List available models on the Ollama server."""
        try:
            response = await self._client.get(f"{self.base_url}/api/tags")
            if response.status_code == 200:
                data = response.json()
                return [m['name'] for m in data.get('models', [])]
            return []
        except Exception:
            return []
    
    async def pull_model(self, model_name: str) -> bool:
        """Pull a model if not already available."""
        try:
            print(f"Pulling model {model_name}... This may take a few minutes.")
            response = await self._client.post(
                f"{self.base_url}/api/pull",
                json={"name": model_name},
                timeout=600.0  # 10 min timeout for large models
            )
            return response.status_code == 200
        except Exception as e:
            print(f"Failed to pull model {model_name}: {e}")
            return False
    
    async def ensure_model_available(self) -> bool:
        """Ensure the configured model is available, pull if needed."""
        models = await self.list_models()
        
        # Check if current model is available
        if any(self.model in m for m in models):
            return True
        
        # Try to pull the model
        print(f"Model {self.model} not found. Attempting to pull...")
        if await self.pull_model(self.model):
            return True
        
        # Fall back to any available lightweight model
        for fallback in self.LIGHTWEIGHT_MODELS:
            if any(fallback.split(':')[0] in m for m in models):
                print(f"Using available model: {fallback}")
                self.model = fallback
                return True
        
        return False
    
    async def generate_content(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        """
        Generate text content using Ollama.
        
        Args:
            prompt: The user prompt/query
            system_prompt: Optional system prompt for context
            
        Returns:
            Generated text response
        """
        if not await self.is_available():
            raise ConnectionError("Ollama server is not available")
        
        # Build messages
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        try:
            response = await self._client.post(
                f"{self.base_url}/api/chat",
                json={
                    "model": self.model,
                    "messages": messages,
                    "stream": False,
                    "keep_alive": "30m",  # Keep model loaded for 30 min
                    "options": {
                        "temperature": 0.6,      # Balanced creativity/speed
                        "num_predict": 1024,     # Enough for detailed answers
                        "num_ctx": 3072,         # Good context window
                        "num_batch": 128,        # Batch size for prompt processing
                        "top_k": 30,             # Balanced token selection
                        "top_p": 0.9,            # Nucleus sampling
                    }
                }
            )
            
            if response.status_code == 200:
                data = response.json()
                return data.get("message", {}).get("content", "")
            else:
                error_text = response.text
                raise Exception(f"Ollama API error: {response.status_code} - {error_text}")
                
        except httpx.TimeoutException:
            raise TimeoutError("Ollama request timed out. Try a smaller model or simpler query.")
        except Exception as e:
            raise Exception(f"Ollama generation failed: {str(e)}")
    
    def generate_content_sync(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        """Synchronous wrapper for generate_content."""
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        
        return loop.run_until_complete(self.generate_content(prompt, system_prompt))


class OllamaServiceSync:
    """
    Synchronous version of OllamaService for use in non-async contexts.
    """
    
    def __init__(
        self, 
        base_url: str = "http://ollama:11434",
        model: str = "phi3:mini",
        timeout: float = 120.0
    ):
        self.base_url = base_url
        self.model = model
        self.timeout = timeout
        self._client = httpx.Client(timeout=timeout)
        
    def is_available(self) -> bool:
        """Check if Ollama server is running."""
        try:
            response = self._client.get(f"{self.base_url}/api/tags")
            return response.status_code == 200
        except Exception:
            return False
    
    def list_models(self) -> list:
        """List available models."""
        try:
            response = self._client.get(f"{self.base_url}/api/tags")
            if response.status_code == 200:
                data = response.json()
                return [m['name'] for m in data.get('models', [])]
            return []
        except Exception:
            return []
    
    def generate_content(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        """Generate text content using Ollama."""
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        try:
            response = self._client.post(
                f"{self.base_url}/api/chat",
                json={
                    "model": self.model,
                    "messages": messages,
                    "stream": False,
                    "keep_alive": "30m",  # Keep model loaded for 30 min
                    "options": {
                        "temperature": 0.6,      # Balanced creativity/speed
                        "num_predict": 1024,     # Enough for detailed answers
                        "num_ctx": 3072,         # Good context window
                        "num_batch": 128,        # Batch size for prompt processing  
                        "top_k": 30,             # Balanced token selection
                        "top_p": 0.9,            # Nucleus sampling
                    }
                }
            )
            
            if response.status_code == 200:
                data = response.json()
                return data.get("message", {}).get("content", "")
            else:
                raise Exception(f"Ollama API error: {response.status_code}")
                
        except httpx.TimeoutException:
            raise TimeoutError("Ollama request timed out")
        except Exception as e:
            raise Exception(f"Ollama generation failed: {str(e)}")


# Global service instance (will be initialized with settings)
ollama_service: Optional[OllamaServiceSync] = None


def get_ollama_service(base_url: str = None, model: str = None) -> OllamaServiceSync:
    """Get or create the global Ollama service instance."""
    global ollama_service
    
    if ollama_service is None:
        from app.config import settings
        ollama_service = OllamaServiceSync(
            base_url=base_url or getattr(settings, 'ollama_base_url', 'http://ollama:11434'),
            model=model or getattr(settings, 'ollama_model', 'phi3:mini')
        )
    
    return ollama_service
