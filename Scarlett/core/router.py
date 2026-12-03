"""
router.py: the assistant's skills. Every file in tools/ adds its skills with @tool, and the brain picks which one to use.

    from router import tool

    @tool("open_website", "Open a website in the browser.", {"url": "The address, e.g. https://example.com"})
    def open_website(url): ...                 # returns text the brain reads back

    @tool("delete_file", "...", {...}, dangerous=True)   # asks you first (Yes / No) before it runs

Parameters are {name: description} (all text, all required) or a full JSON schema for anything fancier.

    @tool("organize_folder", "...", {...}, dangerous=True, explain=preview)
        preview(**args) -> the "Allow this?" text (e.g. the plan of every move). It may raise Skip("nothing to do") to
        answer without asking.
"""
import os, json, time, inspect, importlib, pkgutil, traceback
import config as C, logs

log = logs.get(__name__)
TOOLS = {}
FAILED = []                           # tools/*.py files that didn't load (the self-test after an update checks this)

class Skip(Exception):
    """raised by a skill's explain() when there's nothing to ask about; the message goes back to the brain"""

def tool(name, description, params=None, dangerous=False, explain=None):
    def wrap(fn):
        if isinstance(params, dict) and params.get("type") == "object": schema = params
        else:
            props = {k: {"type": "string", "description": v} for k, v in (params or {}).items()}
            optional = {p.name for p in inspect.signature(fn).parameters.values() if p.default is not inspect.Parameter.empty}
            schema = {"type": "object", "properties": props, "required": [k for k in props if k not in optional]}
        TOOLS[name] = dict(name=name, description=description, schema=schema, fn=fn, dangerous=dangerous, explain=explain)
        return fn
    return wrap

def load_all():
    """import every module in tools/ (each one registers its skills); a broken file is logged and skipped"""
    import tools
    for m in pkgutil.iter_modules(tools.__path__):
        try: importlib.import_module(f"tools.{m.name}")
        except Exception:
            FAILED.append(m.name); log.error("couldn't load tools/%s.py:\n%s", m.name, traceback.format_exc())
    log.info("skills loaded: %s", ", ".join(sorted(TOOLS)))
    return TOOLS

def schemas():
    """the skills in the shape the brain expects (OpenAI tools)"""
    return [{"type": "function", "function": {"name": t["name"], "description": t["description"] + (" (Asks the user first.)" if t["dangerous"] else ""),
                                              "parameters": t["schema"]}} for t in TOOLS.values()]

def run(name, args, confirm=None):
    """run a skill and return its result as text. confirm(question) -> True/False is asked before a dangerous one.
    Errors come back as text too, so the brain can explain them instead of the app crashing."""
    t = TOOLS.get(name)
    if not t: return f"Error: there's no skill called {name!r}."
    if not isinstance(args, dict) or "_raw" in args: return f"Error: the arguments for {name} weren't valid JSON."
    if t["dangerous"]:
        if t.get("explain"):
            try: question = t["explain"](**args)
            except Skip as s: return str(s)
            except TypeError as e: return f"Error: wrong arguments for {name}: {e}"
            except Exception as e:
                log.error("preview for %s failed:\n%s", name, traceback.format_exc()); return f"Error: couldn't prepare {name}: {e}"
        else:
            question = t["description"].split(" (")[0].rstrip(".") + "?" + ("\n\n" + "\n".join(f"{k}: {v}" for k, v in args.items()) if args else "")
        if not (confirm and confirm(question)):
            log.info("skill %s declined by the user", name); return "The user said no, so it wasn't done."
    t0 = time.time()
    try:
        result = t["fn"](**args)
        out = result if isinstance(result, str) else json.dumps(result, ensure_ascii=False, default=str)
    except TypeError as e: out = f"Error: wrong arguments for {name}: {e}"
    except Exception as e:
        log.error("skill %s failed:\n%s", name, traceback.format_exc()); out = f"Error: {name} failed: {e}"
    log.info("skill %s(%s) -> %d chars in %.2fs", name, json.dumps(args, ensure_ascii=False)[:200], len(out), time.time() - t0)
    return out[:8000]
