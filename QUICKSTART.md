# Quick Start Guide - ChatDoc Backend

## Issue: Module Import Error

If you see `ModuleNotFoundError: No module named 'app'`, you need to run from the correct directory.

## Solution: Run from backend directory

```powershell
# Navigate to backend directory
cd d:\work\ChatDoc\backend

# Activate virtual environment (Windows PowerShell)
.\venv\Scripts\Activate.ps1

# Install dependencies (if not already installed)
pip install -r requirements.txt

# Download spaCy model
python -m spacy download en_core_web_sm

# Run the server using the run.py script
python run.py
```

## Alternative: Use uvicorn directly

```powershell
cd d:\work\ChatDoc\backend
.\venv\Scripts\Activate.ps1
uvicorn app.main:app --reload
```

## Verify it's working

Open your browser to:
- API: http://localhost:8000
- Swagger Docs: http://localhost:8000/docs
- Health Check: http://localhost:8000/health

## Common Issues

### 1. PowerShell Execution Policy
If you get an error activating the virtual environment:
```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

### 2. Missing .env file
Create `backend/.env` from `backend/.env.example`:
```env
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_ANON_KEY=your-anon-key
SUPABASE_SERVICE_KEY=your-service-key
GOOGLE_API_KEY=your-gemini-api-key
ENVIRONMENT=development
DEBUG=True
```

**Note**: For Sprint 1, Supabase and Gemini keys are not required. The summarization and NER features will work without them.

### 3. PyTorch Installation Issues
If torch installation fails, install it separately:
```powershell
pip install torch --index-url https://download.pytorch.org/whl/cpu
```

Then install the rest:
```powershell
pip install -r requirements.txt
```

## Current Working Directory Structure

```
D:\work\ChatDoc\
└── backend\            ← START HERE
    ├── venv\
    ├── app\
    │   ├── main.py
    │   ├── config.py
    │   └── ...
    ├── run.py          ← RUN THIS
    ├── requirements.txt
    └── .env
```

## Step-by-Step (Copy and Paste)

```powershell
# 1. Go to backend folder
cd D:\work\ChatDoc\backend

# 2. Activate venv
.\venv\Scripts\Activate.ps1

# 3. Install (if needed)
pip install -r requirements.txt
python -m spacy download en_core_web_sm

# 4. Run!
python run.py
```

You should see:
```
INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
INFO:     Started reloader process
INFO:     Started server process
INFO:     Waiting for application startup.
Loading summarization model: t5-small
Loading NER model: en_core_web_sm
✓ NLP models loaded successfully
INFO:     Application startup complete.
```
