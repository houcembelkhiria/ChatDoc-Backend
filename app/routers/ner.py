from fastapi import APIRouter, HTTPException
from app.models.schemas import TextInput, NERResponse
from app.services.nlp_service import nlp_service

router = APIRouter(prefix="/api/ner", tags=["NLP"])


@router.post("", response_model=NERResponse)
async def extract_entities(input_data: TextInput):
    """
    Extract named entities from text
    
    Args:
        input_data: Text to analyze
        
    Returns:
        List of entities with labels and positions
    """
    try:
        text = input_data.text
        
        # Extract entities
        entities = nlp_service.extract_entities(text)
        
        return NERResponse(
            entities=entities,
            text=text
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"NER extraction failed: {str(e)}")
