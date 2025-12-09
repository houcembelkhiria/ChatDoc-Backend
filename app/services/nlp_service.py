# Try imports, fall back to mock if not installed
try:
    import spacy
    from transformers import pipeline
    MODELS_AVAILABLE = True
except ImportError:
    print("Warning: NLP models not found. Using mock implementation.")
    MODELS_AVAILABLE = False
    spacy = None
    pipeline = None

from typing import List, Dict
from app.config import settings
from app.models.schemas import Entity


class NLPService:
    """Service for NLP operations: summarization and NER"""
    
    def __init__(self):
        """Initialize NLP models - Lazy Loading"""
        self._summarizer = None
        self._ner_model = None
    
    @property
    def summarizer(self):
        if self._summarizer is None and MODELS_AVAILABLE:
            try:
                print(f"Loading summarization model: {settings.summarization_model}")
                self._summarizer = pipeline(
                    "summarization",
                    model=settings.summarization_model,
                    device=-1
                )
            except Exception as e:
                print(f"Error loading summarization model: {e}")
        return self._summarizer

    @property
    def ner_model(self):
        if self._ner_model is None and MODELS_AVAILABLE:
            try:
                print(f"Loading NER model: {settings.ner_model}")
                self._ner_model = spacy.load(settings.ner_model)
            except Exception as e:
                print(f"Error loading NER model: {e}")
        return self._ner_model
    
    def summarize_text(self, text: str, max_length: int = 130, min_length: int = 30) -> str:
        """
        Generate summary of input text
        """
        # Try Gemini first for speed
        if settings.google_api_key:
            try:
                return self._summarize_with_gemini(text)
            except Exception as e:
                print(f"Gemini summarization failed, falling back to local: {e}")

        if self.summarizer:
            try:
                # T5 models work better with shorter inputs
                max_input_length = 512
                if len(text.split()) > max_input_length:
                    text = ' '.join(text.split()[:max_input_length])
                
                summary = self.summarizer(
                    text,
                    max_length=max_length,
                    min_length=min_length,
                    do_sample=False
                )
                return summary[0]['summary_text']
            except Exception as e:
                print(f"Error in summarization: {e}")
                return f"[Error] Summarization failed: {e}"
        else:
            # Mock implementation
            return f"[MOCK SUMMARY] {text[:100]}... (NLP models not installed)"

    def _summarize_with_gemini(self, text: str) -> str:
        """Summarize using Google Gemini"""
        import google.generativeai as genai
        genai.configure(api_key=settings.google_api_key)
        
        # Simple fallback logic for summarization too
        model_name = 'gemini-pro'
        try:
             # Quick check for 1.5 flash availability
             for m in genai.list_models():
                 if 'gemini-1.5-flash' in m.name:
                     model_name = 'gemini-1.5-flash'
                     break
        except:
             pass

        model = genai.GenerativeModel(model_name)
        prompt = f"Please provide a concise summary of the following text:\n\n{text}"
        response = model.generate_content(prompt)
        return response.text
    
    def extract_entities(self, text: str) -> List[Entity]:
        """
        Extract named entities from text
        """
        if self.ner_model:
            try:
                doc = self.ner_model(text)
                entities = []
                for ent in doc.ents:
                    entities.append(Entity(
                        text=ent.text,
                        label=ent.label_,
                        start=ent.start_char,
                        end=ent.end_char
                    ))
                return entities
            except Exception as e:
                print(f"Error in NER: {e}")
                return []
        else:
            # Mock implementation
            return [
                Entity(text="Mock Entity", label="PERSON", start=0, end=11),
                Entity(text="ChatDoc", label="ORG", start=12, end=19)
            ]


# Global NLP service instance
nlp_service = NLPService()
