"""Switching between your Claude accounts by asking ("use my work Claude account")."""
import accounts, brain
import config as C
from router import tool

@tool("list_claude_accounts", "List the user's saved Claude accounts (for Claude as her brain) and which one is in use.")
def list_claude_accounts():
    accs = accounts.all()
    if not accs: return "No Claude accounts yet. Add one in Settings > Claude account > Add account."
    cur = accounts.active()
    lines = [f"- {a['name']}" + ("  (in use)" if cur and a["name"] == cur["name"] else "") for a in accs]
    using = "Claude is her brain now." if C.get("brain.engine") == "anthropic" else "Her brain is currently " + brain.describe() + "."
    return "\n".join(lines) + "\n" + using

@tool("use_claude_account", "Switch to another of the user's saved Claude accounts, e.g. Personal or Work. "
      "With make_brain true, Claude also becomes her brain.",
      {"type": "object", "properties": {"name": {"type": "string", "description": "the account's name"},
                                         "make_brain": {"type": "boolean", "description": "also switch her brain to Claude (default false)"}},
       "required": ["name"]})
def use_claude_account(name, make_brain=False):
    try: n = accounts.use(name)
    except accounts.AccountError as e: return str(e)
    if make_brain is True or str(make_brain).lower() == "true": C.set("brain.engine", "anthropic")
    return f"Now using the Claude account \"{n}\"." + ("" if C.get("brain.engine") == "anthropic" else " (Claude isn't her brain right now; say so if you want it to be.)")
