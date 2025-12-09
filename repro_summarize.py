import requests

data = {"text": "This is a long text that needs to be summarized. It contains many sentences and words about Artificial Intelligence and Natural Language Processing. The goal is to see if the summarization model crashes or works correctly."}
try:
    response = requests.post('http://localhost:8000/api/summarize', json=data)
    print(f"Status Code: {response.status_code}")
    print(f"Response: {response.text}")
except Exception as e:
    print(f"Request failed: {e}")
