"""
Test script for NLP endpoints
"""

import requests
import json

API_BASE_URL = "http://localhost:8000"

# Test text samples
SUMMARY_TEXT = """
Artificial intelligence (AI) is intelligence demonstrated by machines, in contrast to the natural 
intelligence displayed by humans and animals. Leading AI textbooks define the field as the study 
of "intelligent agents": any device that perceives its environment and takes actions that maximize 
its chance of successfully achieving its goals. Colloquially, the term "artificial intelligence" 
is often used to describe machines that mimic "cognitive" functions that humans associate with 
the human mind, such as "learning" and "problem solving". As machines become increasingly capable, 
tasks considered to require "intelligence" are often removed from the definition of AI, a phenomenon 
known as the AI effect. A quip in Tesler's Theorem says "AI is whatever hasn't been done yet."
"""

NER_TEXT = """
Apple Inc. was founded by Steve Jobs, Steve Wozniak, and Ronald Wayne in April 1976 to develop 
and sell Wozniak's Apple I personal computer. The company was incorporated by Jobs and Wozniak 
as Apple Computer, Inc. in January 1977, and sales of its computers, including the Apple II, 
grew quickly. Within a few years, Jobs and Wozniak had hired a staff of computer designers and 
had a production line. Apple went public in 1980 to instant financial success. The company is 
headquartered in Cupertino, California.
"""


def test_summarization():
    """Test the summarization endpoint"""
    print("\n" + "="*60)
    print("Testing Summarization Endpoint")
    print("="*60)
    
    try:
        response = requests.post(
            f"{API_BASE_URL}/api/summarize",
            json={"text": SUMMARY_TEXT},
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            print("✓ Summarization successful!")
            print(f"\nOriginal Length: {result['original_length']} characters")
            print(f"Summary Length: {result['summary_length']} characters")
            print(f"\nSummary:\n{result['summary']}")
        else:
            print(f"✗ Error: {response.status_code}")
            print(response.text)
    except Exception as e:
        print(f"✗ Error: {e}")


def test_ner():
    """Test the NER endpoint"""
    print("\n" + "="*60)
    print("Testing NER Endpoint")
    print("="*60)
    
    try:
        response = requests.post(
            f"{API_BASE_URL}/api/ner",
            json={"text": NER_TEXT},
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            entities = result['entities']
            print(f"✓ NER successful! Found {len(entities)} entities")
            
            # Group entities by label
            entity_groups = {}
            for entity in entities:
                label = entity['label']
                if label not in entity_groups:
                    entity_groups[label] = []
                entity_groups[label].append(entity['text'])
            
            print("\nDetected Entities:")
            for label, texts in entity_groups.items():
                print(f"\n{label}:")
                for text in texts:
                    print(f"  - {text}")
        else:
            print(f"✗ Error: {response.status_code}")
            print(response.text)
    except Exception as e:
        print(f"✗ Error: {e}")


def test_health():
    """Test the health check endpoint"""
    print("\n" + "="*60)
    print("Testing Health Check")
    print("="*60)
    
    try:
        response = requests.get(f"{API_BASE_URL}/health", timeout=5)
        
        if response.status_code == 200:
            result = response.json()
            print("✓ API is healthy!")
            print(f"\nStatus: {result['status']}")
            print(f"Environment: {result['environment']}")
            print("\nModels:")
            for model_type, model_name in result['models'].items():
                print(f"  {model_type}: {model_name}")
        else:
            print(f"✗ Error: {response.status_code}")
    except Exception as e:
        print(f"✗ Error: {e}")
        print("\nMake sure the backend is running:")
        print("  cd backend/app")
        print("  python main.py")


def test_upload():
    """Test the upload endpoint"""
    print("\n" + "="*60)
    print("Testing Upload Endpoint")
    print("="*60)
    
    # Create a dummy text file
    files = {
        'file': ('test_doc.txt', 'This is a sample document for testing the ChatDoc platform.', 'text/plain')
    }
    
    try:
        response = requests.post(
            f"{API_BASE_URL}/api/upload",
            files=files,
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            print("✓ Upload successful!")
            print(f"\nDocument ID: {result['document_id']}")
            print(f"Filename: {result['filename']}")
            print(f"Status: {result['status']}")
            if 'chunks_created' in result:
                print(f"Chunks created: {result['chunks_created']}")
        else:
            print(f"✗ Error: {response.status_code}")
            print(response.text)
    except Exception as e:
        print(f"✗ Error: {e}")


if __name__ == "__main__":
    print("\n╔══════════════════════════════════════════════════════════╗")
    print("║         ChatDoc API Test Suite                          ║")
    print("╚══════════════════════════════════════════════════════════╝")
    
    # Test health check first
    test_health()
    
    # Test endpoints
    test_summarization()
    test_ner()
    test_upload()
    
    print("\n" + "="*60)
    print("Tests Complete!")
    print("="*60 + "\n")
