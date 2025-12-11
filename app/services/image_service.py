"""
Image Generation Service using Ollama for generating visual representations 
(diagrams, charts, etc.) - Self-hosted, no cloud dependencies
"""
from app.config import settings
import re
from typing import Optional, Dict, Any

class ImageGenerationService:
    """Service for generating images and diagrams based on document content"""
    
    def __init__(self):
        self.ollama_service = None
        try:
            from app.services.ollama_service import get_ollama_service
            self.ollama_service = get_ollama_service()
        except Exception as e:
            print(f"ImageGenerationService: Failed to initialize Ollama: {e}")
    
    def is_image_request(self, query: str) -> bool:
        """Check if the user is requesting an image or diagram"""
        image_keywords = [
            r'\b(generate|create|make|draw|show|visualize|diagram|chart|graph|image|picture|illustration|flowchart|mindmap|infographic)\b',
            r'\b(visual|visualization|visually|schematic|schema|figure|plot)\b',
        ]
        query_lower = query.lower()
        return any(re.search(pattern, query_lower) for pattern in image_keywords)
    
    def generate_mermaid_diagram(self, query: str, context: str) -> Optional[Dict[str, Any]]:
        """Generate a Mermaid.js diagram based on the query and context"""
        if not self.ollama_service or not self.ollama_service.is_available():
            print("ImageGenerationService: Ollama not available for diagram generation")
            return None
        
        prompt = f"""Based on the following document content and user request, generate a Mermaid.js diagram.
        
User Request: {query}

Document Content:
{context[:2000]}

Generate a Mermaid.js diagram that best represents the information. Choose the most appropriate diagram type:
- flowchart TD (for processes, workflows)
- sequenceDiagram (for interactions)
- classDiagram (for structures)
- pie (for distributions)

Return ONLY the Mermaid code, starting with the diagram type declaration (e.g., "flowchart TD"). 
Do not include any markdown code block markers or explanation.
Keep it simple and ensure valid Mermaid.js syntax.

Mermaid Diagram:"""

        system_prompt = "You are a diagram generator. Output ONLY valid Mermaid.js code, nothing else."

        try:
            response = self.ollama_service.generate_content(prompt, system_prompt)
            mermaid_code = response.strip()
            
            # Clean up the response
            mermaid_code = mermaid_code.replace('```mermaid', '').replace('```', '').strip()
            
            return {
                "type": "mermaid",
                "code": mermaid_code,
                "description": f"Diagram generated based on: {query[:100]}"
            }
        except Exception as e:
            print(f"ImageGenerationService: Failed to generate diagram: {e}")
            return None
    
    def generate_svg_chart(self, query: str, context: str) -> Optional[Dict[str, Any]]:
        """Generate an SVG chart based on the query and context"""
        if not self.ollama_service or not self.ollama_service.is_available():
            return None
        
        prompt = f"""Based on the following content and request, generate a simple SVG visualization.

User Request: {query}

Document Content:
{context[:1500]}

Generate a simple, clean SVG visualization. Use basic shapes and text.
Keep dimensions reasonable (max 400x300).

Return ONLY the SVG code starting with <svg and ending with </svg>.

SVG:"""

        system_prompt = "You are an SVG generator. Output ONLY valid SVG code, nothing else."

        try:
            response = self.ollama_service.generate_content(prompt, system_prompt)
            svg_code = response.strip()
            
            # Extract SVG if wrapped in anything
            svg_match = re.search(r'<svg[^>]*>.*?</svg>', svg_code, re.DOTALL)
            if svg_match:
                svg_code = svg_match.group(0)
            
            return {
                "type": "svg",
                "code": svg_code,
                "description": f"Visualization for: {query[:100]}"
            }
        except Exception as e:
            print(f"ImageGenerationService: Failed to generate SVG: {e}")
            return None
    
    def generate_ascii_diagram(self, query: str, context: str) -> Optional[str]:
        """Generate an ASCII art diagram as fallback"""
        if not self.ollama_service or not self.ollama_service.is_available():
            return None
        
        prompt = f"""Create a simple ASCII art diagram based on:

Request: {query}
Content: {context[:1000]}

Create a clear ASCII diagram using characters like | - + / \\ [ ] < > etc.
Keep it simple and readable.

ASCII Diagram:"""

        system_prompt = "You are an ASCII art generator. Create simple, clear diagrams."

        try:
            response = self.ollama_service.generate_content(prompt, system_prompt)
            return response.strip()
        except Exception as e:
            print(f"ImageGenerationService: Failed to generate ASCII diagram: {e}")
            return None

# Global instance
image_service = ImageGenerationService()

