"""Apply frontend/supabase/schema.sql to the Supabase database.

Reads the connection string only from SUPABASE_DB_URL; never prints it.
Usage (PowerShell, from the goalmind-3b folder):
    $env:SUPABASE_DB_URL="postgresql://postgres:...@.../postgres?sslmode=require"
    .\\small\\.venv-db\\Scripts\\python scripts\\apply_schema.py
"""
import os
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

import psycopg

SCHEMA = Path(__file__).resolve().parent.parent / "frontend" / "supabase" / "schema.sql"


def scrub(text: str, url: str) -> str:
    """Remove the connection string and password from an error message."""
    text = text.replace(url, "<SUPABASE_DB_URL>")
    pw = urlsplit(url).password
    for secret in filter(None, {pw, pw and unquote(pw)}):
        text = text.replace(secret, "<password>")
    return text


def main() -> int:
    url = os.environ.get("SUPABASE_DB_URL", "").strip()
    if not url:
        print("SUPABASE_DB_URL is not set. Set it in this terminal first, e.g.\n"
              '  $env:SUPABASE_DB_URL="postgresql://postgres:YOUR-PASSWORD@HOST:5432/postgres?sslmode=require"')
        return 1

    sql = SCHEMA.read_text(encoding="utf-8")
    try:
        with psycopg.connect(url, connect_timeout=15) as conn:  # commits on success, rolls back on error
            conn.execute(sql)  # no params -> simple protocol, runs every statement
            conn.execute("notify pgrst, 'reload schema'")
        print(f"Applied {SCHEMA.name} and asked PostgREST to reload its schema cache.")

        with psycopg.connect(url, connect_timeout=15) as conn:
            tables = conn.execute(
                "select c.relname, c.relrowsecurity from pg_class c "
                "join pg_namespace n on n.oid = c.relnamespace "
                "where n.nspname = 'public' and c.relkind in ('r', 'p') order by c.relname"
            ).fetchall()
    except psycopg.Error as e:
        print(f"FAILED ({type(e).__name__}): {scrub(str(e), url)}")
        return 2

    print("\nTables in public schema:")
    for name, _ in tables:
        print(f"  - {name}")
    rls = dict(tables)
    print("\nRow level security:")
    for name in ("chats", "messages"):
        state = "MISSING" if name not in rls else ("enabled" if rls[name] else "DISABLED")
        print(f"  {name}: {state}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
