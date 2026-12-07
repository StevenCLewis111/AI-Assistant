"""
history.py: every conversation is saved in logs/history.db (SQLite), so nothing is lost when the app closes.
The brain only sees the last few turns (settings history_turns); long-term memory comes in Stage 7.

    import history
    history.add("user", "hello"); history.recent(16)  -> [{"role", "content"}, ...]   history.clear_session()
"""
import os, re, json, sqlite3, threading, time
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
    """what her skills did this turn (a JSON list of {name, args, result}), so a correction like "no, that's wrong" has
    something to point at. The brain is shown these as real skill calls, not as a note it could copy."""
    if summary: add("actions", summary)

def parse_actions(c):
    """[{name, args, result}] from a stored actions row (older rows were one line of text: name(args) -> result; …)"""
    try:
        v = json.loads(c)
        if isinstance(v, list): return [a for a in v if isinstance(a, dict) and a.get("name")]
    except (ValueError, TypeError): pass
    return [{"name": m.group(1), "args": ({"was": m.group(2)} if m.group(2) else {}), "result": m.group(3).strip()}
            for m in re.finditer(r"(?:^|; )([a-z_]+)\(([^)]*)\) -> (.*?)(?=; [a-z_]+\(|$)", c or "", re.S)]

def describe_actions(c, limit=500):
    return "; ".join(f"{a['name']}(" + ", ".join(f'{k}="{v}"' for k, v in (a.get("args") or {}).items()) + f") -> {a.get('result', '')}"
                     for a in parse_actions(c))[:limit]

def for_brain(n):
    """the last n user/assistant messages for the brain. The skills she used are put back as the skill calls and results
    they were, between your message and her answer, exactly as the brain made them."""
    with _lock, _db() as con:
        rows = con.execute("SELECT id, role, content FROM messages WHERE session=? AND role IN ('user','assistant','actions') ORDER BY id DESC LIMIT ?",
                           (_session, n * 3)).fetchall()
    rows = list(reversed(rows))
    talk = [i for i, (_, r, _) in enumerate(rows) if r in ("user", "assistant")]
    start = talk[-n] if len(talk) >= n else 0
    while start < len(rows) and rows[start][1] != "user": start += 1
    out = []
    for rid, r, c in rows[start:]:
        if r == "actions":
            if not (c or "").lstrip().startswith("["): continue                   # (notes from before 0.12.10 aren't skill calls)
            acts = parse_actions(c)
            if not acts: continue
            ids = [f"h{rid}_{i}" for i in range(len(acts))]
            out.append({"role": "assistant", "content": "", "tool_calls": [
                {"id": ids[i], "type": "function", "function": {"name": a["name"], "arguments": json.dumps(a.get("args") or {})}}
                for i, a in enumerate(acts)]})
            for i, a in enumerate(acts):
                out.append({"role": "tool", "tool_call_id": ids[i], "content": str(a.get("result", ""))[:800]})
            continue
        if r == "assistant":
            if "</think>" in c: c = c.rsplit("</think>", 1)[1].lstrip()          # (older answers saved with the reasoning in)
            c = re.sub(r"\[Skills I used for this:[^\]]*\]?", "", c).strip()   # (older answers with the note in them)
            if len(c) > 1500: c = c[:1500] + " …"                                # long answers cost memory on every message
            if not c: c = "(done)"
        elif len(c) > 3000: c = c[:3000] + " …"
        out.append({"role": r, "content": c})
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
    names = []
    for (c,) in rows:
        for a in parse_actions(c):
            if a["name"] not in names: names.append(a["name"])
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
        elif r == "actions" and cur: cur["did"] = describe_actions(c)
        elif r == "assistant" and cur:
            if "</think>" in c: c = c.rsplit("</think>", 1)[1]
            cur["said"] = " ".join(c.split())[:160]
        if r == "actions":
            m = PATH.findall(describe_actions(c, 4000))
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


# ---------------------------------------------------------------- past conversations: list them, go back to one
def current(): return _session

def sessions(limit=60):
    """past conversations, newest first: [{id, started, last, title, count}] (title = your first message)"""
    with _lock, _db() as con:
        rows = con.execute("SELECT session, MIN(at), MAX(at), COUNT(*) FROM messages WHERE role IN ('user','assistant') "
                           "GROUP BY session ORDER BY MAX(id) DESC LIMIT ?", (limit,)).fetchall()
        out = []
        for sid, first, last, n in rows:
            t = con.execute("SELECT content FROM messages WHERE session=? AND role='user' ORDER BY id LIMIT 1", (sid,)).fetchone()
            title = " ".join((t[0] if t else "").split())
            out.append({"id": sid, "started": first, "last": last, "count": n, "title": title[:90] + ("…" if len(title) > 90 else "")})
    return out

def messages(sid=None):
    """a conversation's messages, oldest first: [(at, role, content)] (you and her; not the skill calls)"""
    with _lock, _db() as con:
        return con.execute("SELECT at, role, content FROM messages WHERE session=? AND role IN ('user','assistant') ORDER BY id",
                           (sid or _session,)).fetchall()

def open_session(sid):
    """carry on an old conversation: what's said next is added to it, and the brain sees it again"""
    global _session; _session = sid

def last_session():
    s = sessions(1)
    return s[0]["id"] if s else None

def delete_session(sid):
    global _session
    with _lock, _db() as con: con.execute("DELETE FROM messages WHERE session=?", (sid,))
    if sid == _session: clear_session()
