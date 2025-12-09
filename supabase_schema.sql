-- Enable the pgvector extension to work with embedding vectors
create extension if not exists vector;

-- Documents table to store uploaded files metadata
create table if not exists documents (
  id uuid primary key default gen_random_uuid(),
  user_id uuid, -- Link to auth.users if using Supabase Auth
  filename text not null,
  file_path text not null,
  file_type text,
  upload_date timestamptz default now(),
  text_content text, -- Extracted text content
  summary text,
  metadata jsonb default '{}'::jsonb
);

-- Enable Row Level Security (RLS)
alter table documents enable row level security;

-- Create policy to allow all actions for now (development only)
-- In production, restrict to authenticated users: auth.uid() = user_id
create policy "Enable all access for all users" on documents
    for all using (true);

-- Chunks table to store text segments and their embeddings
create table if not exists chunks (
  id uuid primary key default gen_random_uuid(),
  document_id uuid references documents(id) on delete cascade,
  chunk_text text not null,
  chunk_order integer,
  embedding vector(384), -- Dimension 384 for all-MiniLM-L6-v2
  metadata jsonb default '{}'::jsonb
);

-- Index for faster vector similarity search
create index on chunks using ivfflat (embedding vector_cosine_ops)
    with (lists = 100);

-- Enable RLS for chunks
alter table chunks enable row level security;

create policy "Enable all access for all users" on chunks
    for all using (true);

-- Chat history table
create table if not exists chat_history (
  id uuid primary key default gen_random_uuid(),
  user_id uuid,
  document_id uuid references documents(id) on delete set null,
  message text not null,
  response text not null,
  timestamp timestamptz default now(),
  context_chunks uuid[], -- Array of chunk IDs used for context
  metadata jsonb default '{}'::jsonb
);

-- Enable RLS for chat history
alter table chat_history enable row level security;

create policy "Enable all access for all users" on chat_history
    for all using (true);

-- Storage bucket setup (for documentation purposes)
-- Go to Storage in Supabase Dashboard -> Create new bucket 'documents'
-- Policy: Enable public access or authenticated access

-- Function to match related documents
create or replace function match_documents (
  query_embedding vector(384),
  match_threshold float,
  match_count int
)
returns table (
  id uuid,
  chunk_text text,
  similarity float
)
language plpgsql
as $$
begin
  return query
  select
    chunks.id,
    chunks.chunk_text,
    1 - (chunks.embedding <=> query_embedding) as similarity
  from chunks
  where 1 - (chunks.embedding <=> query_embedding) > match_threshold
  order by chunks.embedding <=> query_embedding
  limit match_count;
end;
$$;
