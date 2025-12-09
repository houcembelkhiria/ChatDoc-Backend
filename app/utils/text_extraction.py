import io
import PyPDF2
import docx


def extract_text_from_file(file_content: bytes, file_type: str, filename: str = "") -> str:
    """
    Extract text content from file bytes based on file type or filename
    
    Args:
        file_content: Raw file content in bytes
        file_type: MIME type
        filename: Original filename (optional)
        
    Returns:
        Extracted text string
    """
    try:
        # Normalize inputs
        file_type = (file_type or "").lower()
        filename = (filename or "").lower()
        
        print(f"DEBUG: Extraction - Filename: {filename}, Type: {file_type}, ContentLen: {len(file_content)}")
            
        if "pdf" in file_type or filename.endswith(".pdf"):
            return extract_text_from_pdf(file_content)
        elif "word" in file_type or "docx" in file_type or filename.endswith(".docx"):
            return extract_text_from_docx(file_content)
        elif "text/plain" in file_type or filename.endswith(".txt"):
            return file_content.decode("utf-8")
        else:
            # Try to decode as text for other types
            return file_content.decode("utf-8")
    except Exception as e:
        print(f"Error extracting text: {e}")
        return ""


def extract_text_from_pdf(file_content: bytes) -> str:
    """Extract text from PDF bytes"""
    text = ""
    try:
        pdf_file = io.BytesIO(file_content)
        pdf_reader = PyPDF2.PdfReader(pdf_file)
        
        for page in pdf_reader.pages:
            text += page.extract_text() + "\n"
            
        return text.strip()
    except Exception as e:
        print(f"PDF extraction error: {e}")
        # Return empty string or partial text on error
        return text


def extract_text_from_docx(file_content: bytes) -> str:
    """Extract text from DOCX bytes"""
    text = ""
    try:
        docx_file = io.BytesIO(file_content)
        doc = docx.Document(docx_file)
        
        for paragraph in doc.paragraphs:
            text += paragraph.text + "\n"
            
        return text.strip()
    except Exception as e:
        print(f"DOCX extraction error: {e}")
        return text
