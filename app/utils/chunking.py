from typing import List
from app.config import settings


def split_text_into_chunks(text: str) -> List[str]:
    """
    Split text into chunks for embedding
    
    Args:
        text: Input text
        
    Returns:
        List of text chunks
    """
    chunk_size = settings.chunk_size
    overlap = settings.chunk_overlap
    
    # Simple chunking by characters for now
    # Better approach: split by sentences or paragraphs using NLTK/spacy
    
    if len(text) <= chunk_size:
        return [text]
        
    chunks = []
    start = 0
    text_len = len(text)
    
    while start < text_len:
        end = start + chunk_size
        
        # Adjust end to not cut words in half if possible
        if end < text_len:
            # Look for last space within the chunk
            last_space = text.rfind(' ', start, end)
            if last_space != -1 and last_space > start:
                end = last_space
        
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
            
        start = end - overlap
        
    return chunks
