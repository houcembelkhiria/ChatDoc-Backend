"""
Image Generation Service using Google's Gemini for descriptions 
and generating visual representations (diagrams, charts, etc.)
"""
import google.generativeai as genai
from app.config import settings
import re
import json
from typing import Optional, Dict, Any

class ImageGenerationService:
    """Service for generating images and diagrams based on document content"""
    
    def __init__(self):
        self.model = None
        try:
            genai.configure(api_key=settings.google_api_key)
            self.model = genai.GenerativeModel('gemini-1.5-flash')
        except Exception as e:
            print(f"ImageGenerationService: Failed to initialize: {e}")
    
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
        if not self.model:
            return None
        
        prompt = f"""Based on the following document content and user request, generate a Mermaid.js diagram.
        
User Request: {query}

Document Content:
{context[:3000]}

Generate a Mermaid.js diagram that best represents the information. Choose the most appropriate diagram type:
- flowchart (for processes, workflows)
- sequenceDiagram (for interactions, communications)
- classDiagram (for structures, relationships)
- erDiagram (for data models)
- pie (for distributions)
- gantt (for timelines)
- mindmap (for concepts)

Return ONLY the Mermaid code, starting with the diagram type declaration (e.g., "flowchart TD" or "pie"). 
Do not include any markdown code block markers or explanation.
Make sure the diagram is valid Mermaid.js syntax.

Mermaid Diagram:"""

        try:
            response = self.model.generate_content(prompt)
            mermaid_code = response.text.strip()
            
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
        if not self.model:
            return None
        
        prompt = f"""Based on the following document content and user request, generate an SVG visualization.

User Request: {query}

Document Content:
{context[:2000]}

Generate a simple, clean SVG visualization. Use basic shapes and text to represent the information clearly.
The SVG should be self-contained and use inline styles.
Keep dimensions reasonable (max 600x400).

Return ONLY the SVG code starting with <svg and ending with </svg>.
Do not include any explanation or markdown.

SVG:"""

        try:
            response = self.model.generate_content(prompt)
            svg_code = response.text.strip()
            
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
        if not self.model:
            return None
        
        prompt = f"""Based on the following content and request, create a simple ASCII art diagram or visualization.

Request: {query}
Content: {context[:1500]}

Create a clear ASCII diagram using characters like | - + / \\ [ ] < > etc.
Keep it simple and readable. Use a monospace-friendly format.

ASCII Diagram:"""

        try:
            response = self.model.generate_content(prompt)
            return response.text.strip()
        except Exception as e:
            print(f"ImageGenerationService: Failed to generate ASCII diagram: {e}")
            return None

# Global instance
image_service = ImageGenerationService()
