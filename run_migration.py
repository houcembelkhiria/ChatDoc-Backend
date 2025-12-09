import os
from supabase import create_client
from dotenv import load_dotenv

# Load env vars
load_dotenv()

# We need the SERVICE_ROLE key to run migrations (bypass RLS / admin tasks)
# If not available in env, we might fail. The user's docker-compose.yml had SUPABASE_SERVICE_KEY.
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    print("Error: SUPABASE_URL or SUPABASE_SERVICE_KEY not set.")
    exit(1)

def run_migration():
    print(f"Connecting to Supabase...")
    try:
        supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
        # Try to select from modules table
        print("Checking if 'modules' table exists...")
        res = supabase.table("modules").select("count", count="exact").execute()
        print(f"SUCCESS: Modules table exists. Count: {res.count}")
    except Exception as e:
        print(f"FAILURE: Could not query 'modules' table. Error: {e}")
        print("ACTION REQUIRED: Please run 'modules_migration.sql' in Supabase SQL Editor.")

if __name__ == "__main__":
    run_migration()
