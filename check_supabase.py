import os
import time
from supabase import create_client

# Define the SQL commands to create the schema (based on supabase_schema.sql)
# Note: Usually supabase-py does not support running DDL directly via client if RLS is strict or user is anon.
# However, if we use the service_role key, we *might* be able to use rpc or just raw SQL if extensions allow.
# Standard Supabase way is using the dashboard/CLI for migrations.
# But for this environment, let's try to verify connection first.

def check_supabase():
    print("--- Checking Supabase Connection ---")
    
    # Try reading from .env manually since we often have issues with load_dotenv in this env
    url = os.environ.get("SUPABASE_URL")
    key = os.environ.get("SUPABASE_SERVICE_KEY")
    
    if not url or not key:
        print("Env vars missing in os.environ. Trying to read .env file...")
        try:
            with open('.env') as f:
                for line in f:
                    if line.startswith('SUPABASE_URL='):
                        url = line.split('=', 1)[1].strip().strip('"').strip("'")
                    elif line.startswith('SUPABASE_SERVICE_KEY='):
                        key = line.split('=', 1)[1].strip().strip('"').strip("'")
        except Exception as e:
            print(f"Failed to read .env: {e}")

    if not url or not key:
        print("FAILURE: Could not find SUPABASE_URL or SUPABASE_SERVICE_KEY.")
        return

    print(f"URL: {url}")
    print(f"Key: {key[:5]}...") # Obfuscate
    
    try:
        supabase = create_client(url, key)
        print("Client created.")
        
        # Try a simple select to check connection
        # Even if table doesn't exist, it should return a specific error (404 or 400), not connection refused.
        try:
            res = supabase.table("documents").select("count", count="exact").execute()
            print(f"Connection Successful! Found {res.count} documents.")
            
            # Check chunks table
            res_chunks = supabase.table("chunks").select("count", count="exact").execute()
            print(f"Found {res_chunks.count} chunks.")
            
        except Exception as e:
            print(f"Query Failed (Tables might not exist): {e}")
            if "relation" in str(e) and "does not exist" in str(e):
                print("\n[!] The tables do not exist. You need to run the SQL schema.")
                print("Create a file 'setup_db.py' or check instructions.")
                
    except Exception as e:
        print(f"Connection Failed: {e}")

if __name__ == "__main__":
    check_supabase()
