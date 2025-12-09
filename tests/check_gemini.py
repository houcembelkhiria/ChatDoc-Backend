
import google.generativeai as genai
import os
import sys

# Try to get key from env, but we might need to load it manually if not set in shell
key = os.getenv("GOOGLE_API_KEY")
if not key:
    print("GOOGLE_API_KEY not found in env")
    sys.exit(1)

genai.configure(api_key=key)

models_to_try = [
    "gemini-1.5-flash",
    "gemini-1.5-flash-latest",
    "gemini-1.5-pro",
    "gemini-1.5-pro-latest",
    "gemini-pro",
    "gemini-1.0-pro"
]

print(f"Checking access for API Key: {key[:5]}...")

available_models = []
try:
    for m in genai.list_models():
        if 'generateContent' in m.supported_generation_methods:
            available_models.append(m.name)
            print(f"Found available model: {m.name}")
except Exception as e:
    print(f"Error listing models: {e}")

print("\n--- Testing Generation ---")

working_model = None

for model_name in models_to_try:
    print(f"\nTesting {model_name}...")
    try:
        model = genai.GenerativeModel(model_name)
        response = model.generate_content("Hello, this is a test.")
        print(f"SUCCESS: {model_name} responded: {response.text[:20]}...")
        working_model = model_name
        break
    except Exception as e:
        print(f"FAILED: {model_name} - {str(e)}")

if working_model:
    print(f"\nRECOMMENDATION: Use '{working_model}'")
else:
    print("\nNO WORKING MODEL FOUND.")
