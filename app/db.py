import os, psycopg
from psycopg.rows import dict_row
def connect():
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)
def init_db():
    with connect() as c:
        c.execute("""
        CREATE TABLE IF NOT EXISTS leads (
          id BIGSERIAL PRIMARY KEY, source TEXT NOT NULL, source_type TEXT NOT NULL,
          source_record_id TEXT, title TEXT NOT NULL, post_url TEXT NOT NULL UNIQUE,
          snippet TEXT DEFAULT '', author_name TEXT DEFAULT '', company_name TEXT DEFAULT '',
          country TEXT DEFAULT '', service_category TEXT DEFAULT 'Other',
          intent_type TEXT DEFAULT 'Review', intent_score INTEGER DEFAULT 0,
          published_at TIMESTAMPTZ, published_at_trusted BOOLEAN NOT NULL DEFAULT FALSE,
          first_discovered_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
          post_age_seconds_at_discovery INTEGER, contact_email TEXT DEFAULT '',
          contact_phone TEXT DEFAULT '', raw JSONB DEFAULT '{}'::jsonb
        )""")
        c.execute("ALTER TABLE leads ADD COLUMN IF NOT EXISTS sheet_synced_at TIMESTAMPTZ")
        c.execute("ALTER TABLE leads ADD COLUMN IF NOT EXISTS timestamp_evidence TEXT NOT NULL DEFAULT ''")
        c.execute("""CREATE TABLE IF NOT EXISTS run_log (
          id BIGSERIAL PRIMARY KEY, finished_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), stats JSONB NOT NULL)""")
        c.execute("CREATE INDEX IF NOT EXISTS leads_pub_idx ON leads(published_at DESC)")
        c.execute("CREATE INDEX IF NOT EXISTS leads_intent_idx ON leads(intent_type,intent_score DESC)")
