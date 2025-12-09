from fastapi import APIRouter, HTTPException
from app.models.schemas import TextInput, SummaryResponse
from app.services.nlp_service import nlp_service

router = APIRouter(prefix="/api/summarize", tags=["NLP"])


@router.post("", response_model=SummaryResponse)
async def summarize_text(input_data: TextInput):
    """
    Generate a summary of the input text
    
    Args:
        input_data: Text to summarize
        
    Returns:
        Summary with original and summary lengths
    """
    try:
        text = input_data.text
        
        # Generate summary
        summary = nlp_service.summarize_text(text)
        
        return SummaryResponse(
            summary=summary,
            original_length=len(text),
            summary_length=len(summary)
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Summarization failed: {str(e)}")
