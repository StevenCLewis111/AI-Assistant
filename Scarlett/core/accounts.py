"""
accounts.py: your Claude accounts, for when Claude is her brain. Each one is a name and an API key from the Claude Console
(console.anthropic.com), so you can keep e.g. "Personal" and "Work" and switch with one click. The keys live in
config/.env (never in settings.json); settings.json only has the names and which one is in use.

Anthropic doesn't let apps like this sign in with a claude.ai account or use a Pro/Max subscription, so a Console API key
(pay per use) is how she reaches Claude. sign_in() opens the Console page where you log in and make one.

    accounts.all() -> [{"name", "key"}]     accounts.active() -> the one in use, or None     accounts.key() -> its API key
    accounts.add(name, api_key)             accounts.use(name)       accounts.remove(name)      accounts.check(api_key)
"""
import re, json, urllib.request, urllib.error, webbrowser
import config as C, logs

log = logs.get(__name__)
KEYS_PAGE = "https://console.anthropic.com/settings/keys"
LEGACY = "ANTHROPIC_API_KEY"

class AccountError(ValueError): pass

def _slug(name): return re.sub(r"[^A-Z0-9]+", "_", name.upper()).strip("_")[:40] or "ACCOUNT"

def all():
    accs = [dict(a) for a in (C.get("claude.accounts") or []) if a.get("name")]
    if not accs and C.env(LEGACY):                                   # the single key from before accounts existed
        accs = [{"name": "My account", "key": LEGACY}]; C.set("claude.accounts", accs); C.set("claude.active", "My account")
    return accs

def active():
    accs = all(); name = C.get("claude.active") or ""
    return next((a for a in accs if a["name"].lower() == name.lower()), accs[0] if accs else None)

def key():
    """the API key Claude-as-her-brain should use right now ('' if there's no account)"""
    a = active()
    return (C.env(a["key"]) if a else "") or C.env(LEGACY)

def masked(api_key):
    return (api_key[:10] + "…" + api_key[-4:]) if api_key and len(api_key) > 16 else "(none)"

def check(api_key, timeout=15):
    """does this key work? (True, '') or (False, why) — asks Claude for its list of models, which costs nothing"""
    api_key = (api_key or "").strip()
    if not api_key: return False, "There's no key."
    if not api_key.startswith("sk-ant-"): return False, "That doesn't look like a Claude API key (they start with sk-ant-)."
    req = urllib.request.Request("https://api.anthropic.com/v1/models?limit=1",
                                 headers={"x-api-key": api_key, "anthropic-version": "2023-06-01"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r: json.load(r); return True, ""
    except urllib.error.HTTPError as e:
        if e.code in (401, 403): return False, "Claude says that key isn't valid (it may have been deleted or mistyped)."
        return False, f"Claude answered with an error ({e.code}). Try again in a moment."
    except (urllib.error.URLError, OSError) as e:
        return False, f"I couldn't reach Claude to check it ({getattr(e, 'reason', e)}). Check the internet connection."

def add(name, api_key, verify=True):
    name = " ".join(str(name or "").split())[:40]; api_key = (api_key or "").strip()
    if not name: raise AccountError("Give the account a name, e.g. Personal or Work.")
    if verify:
        ok, why = check(api_key)
        if not ok: raise AccountError(why)
    accs = [a for a in all() if a["name"].lower() != name.lower()]
    env = "ANTHROPIC_KEY_" + _slug(name)
    C.set_env(env, api_key)
    accs.append({"name": name, "key": env}); C.set("claude.accounts", accs); C.set("claude.active", name)
    log.info("Claude account added: %s", name)
    return name

def use(name):
    a = next((a for a in all() if a["name"].lower() == str(name).strip().lower()), None)
    if not a: raise AccountError(f"There's no Claude account called {name!r}. Accounts: " + (", ".join(x["name"] for x in all()) or "none yet"))
    C.set("claude.active", a["name"]); return a["name"]

def remove(name):
    accs = all(); a = next((x for x in accs if x["name"].lower() == str(name).strip().lower()), None)
    if not a: raise AccountError(f"There's no Claude account called {name!r}.")
    C.set("claude.accounts", [x for x in accs if x is not a and x["name"] != a["name"]])
    if a["key"] != LEGACY: C.set_env(a["key"], "")
    else: C.set_env(LEGACY, "")
    if (C.get("claude.active") or "").lower() == a["name"].lower():
        rest = C.get("claude.accounts") or []; C.set("claude.active", rest[0]["name"] if rest else "")
    return a["name"]

def sign_in():
    """open the Claude Console where you log in (any of your accounts) and make an API key to paste back here"""
    webbrowser.open(KEYS_PAGE); return KEYS_PAGE
