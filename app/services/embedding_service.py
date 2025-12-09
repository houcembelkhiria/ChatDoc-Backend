import sys

# Try imports, fall back to mock if not installed
try:
    from sentence_transformers import SentenceTransformer
    MODELS_AVAILABLE = True
except ImportError:
    print("Warning: Sentence Transformers not found. Using mock implementation.")
    MODELS_AVAILABLE = False
    SentenceTransformer = None

from typing import List
from app.config import settings


class EmbeddingService:
    """Service for generating text embeddings"""
    
    def __init__(self):
        self.model = None
        if MODELS_AVAILABLE:
            self._load_model()
            
    def _load_model(self):
        """Load the sentence transformer model"""
        try:
            print(f"Loading embedding model: {settings.embedding_model}")
            self.model = SentenceTransformer(settings.embedding_model)
            print("✓ Embedding model loaded successfully")
        except Exception as e:
            print(f"Error loading embedding model: {e}")
            self.model = None
            
    def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        """
        Generate embeddings for a list of texts
        
        Args:
            texts: List of text strings
            
        Returns:
            List of embedding vectors (list of floats)
        """
        if self.model:
            try:
                embeddings = self.model.encode(texts)
                return embeddings.tolist()
            except Exception as e:
                print(f"Error generating embeddings: {e}")
                return self._generate_mock_embeddings(len(texts))
        else:
            return self._generate_mock_embeddings(len(texts))
            
    def _generate_mock_embeddings(self, count: int) -> List[List[float]]:
        """Generate mock embeddings of correct dimension"""
        # all-MiniLM-L6-v2 has dimension 384
        dimension = 384
        import random
        return [[random.random() for _ in range(dimension)] for _ in range(count)]
        
    def generate_query_embedding(self, query: str) -> List[float]:
        """Generate embedding for a single query string"""
        if self.model:
            try:
                embedding = self.model.encode(query)
                return embedding.tolist()
            except Exception as e:
                print(f"Error embedding query: {e}")
                return self._generate_mock_embeddings(1)[0]
        else:
            return self._generate_mock_embeddings(1)[0]


# Global embedding service instance
embedding_service = EmbeddingService()
