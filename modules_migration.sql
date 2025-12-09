-- 1. Create Modules Table
CREATE TABLE IF NOT EXISTS modules (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid REFERENCES auth.users(id), -- Owner
  name text NOT NULL,
  description text,
  created_at timestamptz DEFAULT now(),
  metadata jsonb DEFAULT '{}'::jsonb
);

-- Enable RLS on modules
ALTER TABLE modules ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can manage their own modules"
ON modules
FOR ALL
USING (auth.uid() = user_id);


-- 2. Update Documents to belong to a Module
-- We add a foreign key. Existing docs will have null module_id (global?) or we can migrate them.
ALTER TABLE documents 
ADD COLUMN IF NOT EXISTS module_id uuid REFERENCES modules(id) ON DELETE CASCADE;

-- Update RLS for documents to check module ownership if module_id is present
-- (The existing "Users can view their own documents" policy checks user_id, which is still fine.
--  We assume documents.user_id matches modules.user_id).


-- 3. Enhance Chat History for Sessions and Modules
-- We'll create a new table 'chat_sessions' to organize chats into threads
CREATE TABLE IF NOT EXISTS chat_sessions (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  module_id uuid REFERENCES modules(id) ON DELETE CASCADE,
  user_id uuid, -- For RLS
  title text,
  created_at timestamptz DEFAULT now(),
  updated_at timestamptz DEFAULT now()
);

ALTER TABLE chat_sessions ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can manage their own chat sessions"
ON chat_sessions
FOR ALL
USING (auth.uid() = user_id);

-- 4. Update Chat History to link to Session
-- We will modify the existing 'chat_history' or just assume it links to documents?
-- The user wants "Chat History". Standard pattern is Message table linked to Session.
-- The existing 'chat_history' table is a bit rigid (Message+Response in one row). 
-- Let's stick to it for simplicity but add 'session_id'.
ALTER TABLE chat_history
ADD COLUMN IF NOT EXISTS session_id uuid REFERENCES chat_sessions(id) ON DELETE CASCADE;

-- Also add module_id to chat_history for easy filtering if needed, though session_id->module_id implies it.
ALTER TABLE chat_history
ADD COLUMN IF NOT EXISTS module_id uuid REFERENCES modules(id) ON DELETE CASCADE;
