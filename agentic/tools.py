"""The three tools. Each one returns a list of {"label", "text"} results.

A tool raises ToolError when the agent can do something about the problem
(fix the SQL, rewrite the query...). The message is shown to the agent.
"""
import re
import sqlite3
import time
from pathlib import Path

from langchain_core.tools import tool

DB_PATH = Path(__file__).parent.parent / "database" / "deliveries.db"
MAX_ROWS = 30
SQL_TIMEOUT = 3  # seconds


class ToolError(Exception):
    pass


@tool
def search_documents(query: str) -> list:
    """Search the PDF documents (DHL terms, EU parcel regulation, FTC rules)."""
    from search import search  # loads the embedding model, so only when needed
    from answer import MIN_SCORE
    good = [p for p in search(query, 5) if p["score"] >= MIN_SCORE]
    return [{"label": f"{p['source']}, page {p['page']}", "text": p["text"]} for p in good]


def read_only(action, arg1, arg2, database, trigger):
    """SQLite asks this function before every operation: only reading is allowed."""
    if action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE):
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_READ and not arg1.startswith("sqlite_"):
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


@tool
def query_database(sql: str) -> list:
    """Run one read-only SQLite SELECT query on the deliveries database."""
    if not DB_PATH.exists():
        raise ToolError("The database does not exist. Run: python database/create_db.py")
    sql = sql.strip().rstrip(";")
    if not re.match(r"(?i)(select|with)\b", sql):
        raise ToolError("Only SELECT queries are allowed.")
    db = sqlite3.connect(f"{DB_PATH.as_uri()}?mode=ro", uri=True)  # lock 1: read-only file
    try:
        db.set_authorizer(read_only)                               # lock 2: read-only actions
        end = time.monotonic() + SQL_TIMEOUT
        db.set_progress_handler(lambda: time.monotonic() > end, 10_000)
        cursor = db.execute(sql)
        rows = cursor.fetchmany(MAX_ROWS + 1)
        columns = [c[0] for c in cursor.description]
    except (sqlite3.Error, sqlite3.Warning) as error:
        raise ToolError(f"SQL error: {error}")
    finally:
        db.close()
    if not rows:
        return []
    table = [" | ".join(columns)] + [" | ".join(map(str, r)) for r in rows[:MAX_ROWS]]
    if len(rows) > MAX_ROWS:
        table.append(f"(only the first {MAX_ROWS} rows are shown)")
    return [{"label": "deliveries.db", "text": f"SQL: {sql}\n" + "\n".join(table)}]


@tool
def search_web(query: str) -> list:
    """Search the web for recent or external information."""
    from ddgs import DDGS
    from ddgs.exceptions import DDGSException
    try:
        found = DDGS(timeout=10).text(query, max_results=5)
    except DDGSException as error:
        if "No results" in str(error):
            return []
        raise ToolError(f"Web search failed: {error}")
    return [{"label": r["href"], "text": f"{r['title']}\n{r['body'][:500]}"}
            for r in found if r["href"].startswith(("http://", "https://"))]
