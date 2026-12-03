"""
history.py: every conversation is saved in logs/history.db (SQLite), so nothing is lost when the app closes.
The brain only sees the last few turns (settings history_turns); long-term memory comes in Stage 7.

    import history
    history.add("user", "hello"); history.recent(16)  -> [{"role", "content"}, ...]   history.clear_session()
"""
import os, sqlite3, threading, time
import config as C

_lock = threading.Lock()
_session = time.strftime("%Y%m%d-%H%M%S")
_db_path = None

def _db():
    global _db_path
    _db_path = _db_path or C.path("logs", "history.db")
    os.makedirs(os.path.dirname(_db_path), exist_ok=True)
    con = sqlite3.connect(_db_path)
    con.execute("CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY, session TEXT, at TEXT, role TEXT, content TEXT)")
    return con

def use(path):
    """keep history somewhere else (the tests use a temporary file)"""
    global _db_path; _db_path = path

def add(role, content):
    with _lock, _db() as con:
        con.execute("INSERT INTO messages (session, at, role, content) VALUES (?, ?, ?, ?)",
                    (_session, time.strftime("%Y-%m-%d %H:%M:%S"), role, content))

def recent(n):
    """the last n user/assistant messages of this session, oldest first"""
    with _lock, _db() as con:
        rows = con.execute("SELECT role, content FROM messages WHERE session=? AND role IN ('user','assistant') ORDER BY id DESC LIMIT ?",
                           (_session, n)).fetchall()
    return [{"role": r, "content": c} for r, c in reversed(rows)]

def clear_session():
    """a fresh start for the brain (the old messages stay in the database)"""
    global _session; _session = time.strftime("%Y%m%d-%H%M%S-") + str(int(time.time() * 1000) % 1000)
