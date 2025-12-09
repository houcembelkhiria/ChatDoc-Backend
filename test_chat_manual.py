import requests
import json

API_URL = "http://localhost:8000/api/chat"
TOKEN = "TEST_TOKEN_123"

def test_chat():
    headers = {
        "Authorization": f"Bearer {TOKEN}",
        "Content-Type": "application/json"
    }
    
    # 1. Test Greeting matches
    payload = {
        "message": "Hello, who are you?",
        "knowledge_base": "general" 
    }
    
    print(f"Sending request to {API_URL}...")
    try:
        response = requests.post(API_URL, json=payload, headers=headers)
        print(f"Status Code: {response.status_code}")
        if response.status_code == 200:
            print("Response:", json.dumps(response.json(), indent=2))
        else:
            print("Error:", response.text)
    except Exception as e:
        print(f"Failed to connect: {e}")

if __name__ == "__main__":
    test_chat()
