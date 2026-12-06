"""
history.py: every conversation is saved in logs/history.db (SQLite), so nothing is lost when the app closes.
The brain only sees the last few turns (settings history_turns); long-term memory comes in Stage 7.

    import history
    history.add("user", "hello"); history.recent(16)  -> [{"role", "content"}, ...]   history.clear_session()
"""
import os, re, sqlite3, threading, time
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

def add_actions(summary):
    """what her skills did this turn (kept beside the answer so a correction like "no, that's wrong" has something to point at)"""
    if summary: add("actions", summary)

def for_brain(n):
    """the last n user/assistant messages for the brain, each answer carrying a note of the skills she used for it"""
    with _lock, _db() as con:
        rows = con.execute("SELECT role, content FROM messages WHERE session=? AND role IN ('user','assistant','actions') ORDER BY id DESC LIMIT ?",
                           (_session, n * 2)).fetchall()
    out, pending = [], None
    for r, c in reversed(rows):
        if r == "actions": pending = c; continue
        if r == "assistant":
            if "</think>" in c: c = c.rsplit("</think>", 1)[1].lstrip()          # (older answers saved with the reasoning in)
            if len(c) > 1500: c = c[:1500] + " …"                                # long answers cost memory on every message
            if pending: c = f"{c}\n\n[Skills I used for this: {pending}]"
        elif len(c) > 3000: c = c[:3000] + " …"
        pending = None
        out.append({"role": r, "content": c})
    out = out[-n:]
    while out and out[0]["role"] != "user": out.pop(0)
    return out

def recent_user_text(k=3):
    """the user's last k messages, joined (so a follow-up like "no, wrong one" still finds the right skills)"""
    with _lock, _db() as con:
        rows = con.execute("SELECT content FROM messages WHERE session=? AND role='user' ORDER BY id DESC LIMIT ?", (_session, k)).fetchall()
    return " ".join(c for (c,) in rows)

def recent_skills(k=2):
    """names of the skills used in the last k turns, newest first"""
    with _lock, _db() as con:
        rows = con.execute("SELECT content FROM messages WHERE session=? AND role='actions' ORDER BY id DESC LIMIT ?", (_session, k)).fetchall()
    import re
    names = []
    for (c,) in rows:
        for n in re.findall(r"(?:^|; )([a-z_]+)\(", c):
            if n not in names: names.append(n)
    return names

PATH = re.compile(r"[A-Za-z]:[\\/][^\n\"'<>|*?;]*")

def notes(skip_last=6, turns=10, limit=2500):
    """the older part of this conversation, condensed: what was asked and what her skills did, one line each, plus the
    folder you've been working in. (The last skip_last messages are left out: the brain sees those in full.)"""
    with _lock, _db() as con:
        rows = con.execute("SELECT role, content FROM messages WHERE session=? AND role IN ('user','assistant','actions') ORDER BY id",
                           (_session,)).fetchall()
    talk = [i for i, (r, _) in enumerate(rows) if r in ("user", "assistant")]
    cut = talk[-skip_last] if skip_last and len(talk) >= skip_last else (talk[0] if talk else 0)
    if skip_last and len(talk) < skip_last: cut = len(rows)                      # all of it is still in the recent messages
    older, out, cur, folder = rows[:cut], [], None, ""
    for r, c in older:
        if r == "user":
            if cur: out.append(cur)
            cur = {"asked": " ".join(c.split())[:160], "did": "", "said": ""}
            m = PATH.findall(c)
            if m: folder = m[-1].strip().rstrip(".,")
        elif r == "actions" and cur: cur["did"] = c
        elif r == "assistant" and cur:
            if "</think>" in c: c = c.rsplit("</think>", 1)[1]
            cur["said"] = " ".join(c.split())[:160]
        if r == "actions":
            m = PATH.findall(c)
            if m: folder = m[-1].replace("\\\\", "\\").strip().rstrip(".,'\"")
    if cur: out.append(cur)
    lines = []
    for t in out[-turns:]:
        line = f"- Asked: {t['asked']}"
        if t["did"]: line += f"\n  Did: {t['did'][:500]}"
        elif t["said"]: line += f"\n  Answered: {t['said']}"
        lines.append(line)
    text = "\n".join(lines)
    while len(text) > limit and len(lines) > 1: lines.pop(0); text = "\n".join(lines)
    if folder: text = f"Folder we've been working in: {folder}\n" + text
    return text.strip()

def clear_session():
    """a fresh start for the brain (the old messages stay in the database)"""
    global _session; _session = time.strftime("%Y%m%d-%H%M%S-") + str(int(time.time() * 1000) % 1000)
