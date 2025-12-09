import asyncio
import os
import sys

# Add app to path
sys.path.insert(0, os.getcwd())

from app.services.rag_service import rag_service
from app.services.file_service import file_service

async def test_module_logic():
    print("Testing RAG Service Module Logic...")
    
    # 1. Test Retrieval with random Module ID (Should return empty list, not crash)
    random_module_id = "00000000-0000-0000-0000-000000000000"
    try:
        results = rag_service.retrieve_documents("hello", module_id=random_module_id)
        print(f"Retrieval Success (Expected Empty): {results}")
    except Exception as e:
        print(f"Retrieval FAILED: {e}")
        import traceback
        traceback.print_exc()

    # 2. Test File Service Upload Logic (Dry run check of signature)
    # We won't actually upload file objects here easily without mocking, 
    # but we can check if the method signature accepts module_id
    import inspect
    sig = inspect.signature(file_service.process_upload)
    if 'module_id' in sig.parameters:
         print("FileService.process_upload accepts 'module_id': YES")
    else:
         print("FileService.process_upload accepts 'module_id': NO")

if __name__ == "__main__":
    loop = asyncio.get_event_loop()
    loop.run_until_complete(test_module_logic())
