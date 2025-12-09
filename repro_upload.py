import requests

files = {'file': ('test.txt', 'This is a test content for upload debugging.')}
try:
    response = requests.post('http://localhost:8000/api/upload', files=files)
    print(f"Status Code: {response.status_code}")
    print(f"Response: {response.text}")
except Exception as e:
    print(f"Request failed: {e}")
