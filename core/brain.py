"""
brain.py: talks to the language model. One function for every engine:

    import brain
    for kind, value in brain.chat(messages, tools):
        kind == "text"       value = the next piece of the answer (show it as it arrives)
        kind == "tool_call"  value = dict(id, name, args)  (the router runs it; the result goes back in as a "tool" message)
        kind == "done"       value = the reason it stopped ("stop", "tool_calls", "length")

messages use the OpenAI shape: {"role": "system"|"user"|"assistant"|"tool", "content": ...}, an assistant message can carry
"tool_calls", a tool message carries "tool_call_id". tools are the router's schemas (router.schemas()).

Engines (settings brain.engine): ollama / llama / openai speak the OpenAI API; anthropic is translated.
"""
import json, re, urllib.request, urllib.error
import config as C, logs

log = logs.get(__name__)
_stop = {"now": False}

class BrainError(RuntimeError): pass

def stop(): _stop["now"] = True          # the Stop button: the current answer ends at the next piece
def interrupt(): _stop["now"] = True     # a message sent while she works: cut what she's writing, so she reads it straight away

def describe():
    e = C.get("brain.engine")
    return {"ollama": f"{C.get('brain.model')} on this PC (Ollama)", "llama": "llama-server (local)",
            "openai": "OpenAI-compatible service", "anthropic": f"Claude ({C.get('brain.cloud_model') or 'claude-sonnet-5-5'}" + _acct() + ")"}.get(e, e)

def _acct():
    try:
        import accounts; a = accounts.active()
        return f", {a['name']}" if a and len(accounts.all()) > 1 else ""
    except Exception: return ""

def _endpoint():
    e = C.get("brain.engine")
    if e == "ollama":
        import local_ai
        if not local_ai.running(): local_ai.start()
        return C.get("brain.ollama_url").rstrip("/"), ""
    if e == "llama": return C.get("brain.url").rstrip("/"), ""
    if e == "openai": return C.get("brain.url").rstrip("/"), C.env("OPENAI_API_KEY")
    raise BrainError(f"Unknown engine {e!r} (settings brain.engine)")

# ---------------------------------------------------------------- models that think out loud
# Some local brains (Qwen3 "thinking" models) always reason before answering, even when told not to, and their reasoning
# arrives in the answer with only a closing </think> tag. Each model is checked once and remembered (brain.think_mode):
#   none      doesn't think out loud: answers stream straight to the screen
#   separate  thinks anyway: Ollama is asked to hand the thinking over separately, so the answer stays clean
#   hold      thinks and leaks it even so: the answer is held back until the thinking is over, then shown
def model_name():
    return (C.get("brain.model") or "") if C.get("brain.engine") in ("ollama", "llama") else ""

def think_mode():
    m = model_name()
    if not m: return "none"
    return (C.get("brain.think_mode") or {}).get(m, "unknown")

def learn_think(leaked):
    """after an answer: did the reasoning leak into it (an orphan </think>)?"""
    m = model_name()
    if not m: return
    modes = dict(C.get("brain.think_mode") or {}); now = modes.get(m, "unknown")
    new = ("separate" if now == "unknown" and C.get("brain.engine") == "ollama" else "hold") if leaked else (now if now != "unknown" else "none")
    if new != now:
        modes[m] = new; C.set("brain.think_mode", modes); log.info("brain %s thinks out loud: %s", m, new)

CRASHED = re.compile(r"forcibly closed|connection reset|EOF|broken pipe|runner process has terminated|out of memory|CUDA error|"
                     r"llama runner|signal: killed|exit status", re.I)

def chat(messages, tools=None):
    _stop["now"] = False
    e = C.get("brain.engine")
    if e == "anthropic": yield from _anthropic(messages, tools); return
    for attempt in (1, 2):                      # a local brain that falls over (usually out of graphics memory) gets one more go
        started = False
        try:
            for ev in (_ollama(messages, tools) if e == "ollama" else _openai(messages, tools)):
                started = True; yield ev
            return
        except BrainError as err:
            if attempt == 2 or started or not CRASHED.search(str(err)): 
                if CRASHED.search(str(err)):
                    raise BrainError("My brain crashed on the PC (Ollama stopped mid-answer). That's usually the graphics card running "
                                     "out of memory: try /clear for a fresh start, close other big programs or games, or pick a "
                                     "smaller model in Settings. (" + str(err)[:160] + ")") from None
                raise
            log.warning("the brain crashed, trying once more: %s", err)
            import time; time.sleep(2)

# ---------------------------------------------------------------- Ollama, spoken to directly
# (its OpenAI-style door can't set how much it reads at once: by default only 2-4 thousand tokens, and it silently drops
# the beginning (her instructions and skills) when there's more. Here num_ctx makes room for all of it.)
def to_ollama(messages):
    out, names = [], {}
    for m in messages:
        n = {"role": m["role"], "content": m.get("content") or ""}
        for c in m.get("tool_calls") or []: names[c.get("id")] = (c.get("function") or {}).get("name", "")
        if m.get("tool_calls"):
            n["tool_calls"] = []
            for c in m["tool_calls"]:
                fn = c.get("function") or {}; args = fn.get("arguments")
                if isinstance(args, str):
                    try: args = json.loads(args) if args.strip() else {}
                    except ValueError: args = {}
                n["tool_calls"].append({"function": {"name": fn.get("name", ""), "arguments": args or {}}})
        if m["role"] == "tool" and names.get(m.get("tool_call_id")): n["tool_name"] = names[m["tool_call_id"]]
        out.append(n)
    return out

def parse_ollama_stream(lines):
    calls, reason = [], "stop"
    for raw in lines:
        if _stop["now"]: reason = "stopped"; break
        line = raw.decode("utf-8", errors="replace").strip() if isinstance(raw, bytes) else raw.strip()
        if not line: continue
        try: obj = json.loads(line)
        except ValueError: continue
        if obj.get("error"): raise BrainError("The brain said: " + str(obj["error"])[:300])
        msg = obj.get("message") or {}
        if msg.get("thinking"): yield "thinking", msg["thinking"]          # kept off the screen
        if msg.get("content"): yield "text", msg["content"]
        for c in msg.get("tool_calls") or []:
            fn = c.get("function") or {}; args = fn.get("arguments")
            if isinstance(args, str):
                try: args = json.loads(args)
                except ValueError: args = {"_raw": args}
            calls.append({"id": f"call_{len(calls)}", "name": fn.get("name", ""), "args": args or {}})
        if obj.get("done"):
            reason = obj.get("done_reason") or "stop"; break
    for c in calls: yield "tool_call", c
    yield "done", "tool_calls" if calls else reason

def _ollama(messages, tools):
    base, _ = _endpoint()
    base = re.sub(r"/v1/?$", "", base)
    body = {"model": C.get("brain.model") or "llama3.2:3b", "messages": to_ollama(messages), "stream": True,
            "think": bool(C.get("brain.thinking", False)) or think_mode() == "separate",
            "options": {"num_ctx": int(C.get("brain.context", 8192)), "temperature": C.get("brain.temperature", 0.6),
                        "num_predict": C.get("brain.max_tokens", 2048)}}
    try:
        import speed
        if speed.brain_threads(): body["options"]["num_thread"] = speed.brain_threads()     # gentle: half the cores
    except Exception: pass
    if tools: body["tools"] = tools
    log.debug("request to %s: %s", base, json.dumps(body)[:4000])
    try: resp = _post_stream(base + "/api/chat", body, {})
    except BrainError as e:
        if "think" in str(e).lower() and "support" in str(e).lower():               # an older brain without a thinking switch
            body.pop("think", None); resp = _post_stream(base + "/api/chat", body, {})
        else: raise
    with resp: yield from parse_ollama_stream(resp)

# ---------------------------------------------------------------- OpenAI-compatible (llama-server, Ollama, LM Studio, OpenAI)
def _post_stream(url, body, headers):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json", **headers})
    try: resp = urllib.request.urlopen(req, timeout=600)
    except urllib.error.HTTPError as e:
        raise BrainError(f"The brain said no ({e.code}): {e.read().decode(errors='replace')[:300]}") from None
    except (urllib.error.URLError, OSError) as e:
        raise BrainError(f"Couldn't reach the brain at {url}: {getattr(e, 'reason', e)}") from None
    return resp

def sse_lines(resp):
    """the data: payloads of a server-sent-event stream"""
    for raw in resp:
        line = raw.decode("utf-8", errors="replace").strip()
        if line.startswith("data:"):
            data = line[5:].strip()
            if data == "[DONE]": return
            yield data

def parse_openai_stream(chunks):
    """turn OpenAI stream chunks (JSON strings) into ("text"|"tool_call"|"done", value) events. Tool calls arrive in pieces,
    keyed by index; they're handed on whole once the stream says it's finished."""
    calls, reason = {}, "stop"
    for data in chunks:
        if _stop["now"]: reason = "stopped"; break
        try: obj = json.loads(data)
        except ValueError: continue
        for ch in obj.get("choices") or []:
            d = ch.get("delta") or {}
            if d.get("content"): yield "text", d["content"]
            for tc in d.get("tool_calls") or []:
                c = calls.setdefault(tc.get("index", 0), {"id": "", "name": "", "args": ""})
                if tc.get("id"): c["id"] = tc["id"]
                fn = tc.get("function") or {}
                if fn.get("name"): c["name"] += fn["name"]
                if fn.get("arguments"): c["args"] += fn["arguments"]
            if ch.get("finish_reason"): reason = ch["finish_reason"]
    for i in sorted(calls):
        c = calls[i]
        try: args = json.loads(c["args"]) if c["args"].strip() else {}
        except ValueError: args = {"_raw": c["args"]}
        yield "tool_call", {"id": c["id"] or f"call_{i}", "name": c["name"], "args": args}
    if calls and reason == "stop": reason = "tool_calls"
    yield "done", reason

def _openai(messages, tools):
    base, key = _endpoint()
    body = {"model": C.get("brain.model") or "local", "messages": messages, "stream": True,
            "temperature": C.get("brain.temperature", 0.6), "max_tokens": C.get("brain.max_tokens", 2048)}
    if tools: body["tools"] = tools
    if C.get("brain.engine") == "llama" and not C.get("brain.thinking", False):
        body["chat_template_kwargs"] = {"enable_thinking": False}     # thinking models answer straight away (much faster on the A380)
    log.debug("request to %s: %s", base, json.dumps(body)[:4000])
    resp = _post_stream(base + "/chat/completions", body, {"Authorization": f"Bearer {key}"} if key else {})
    with resp: yield from parse_openai_stream(sse_lines(resp))

# ---------------------------------------------------------------- Anthropic (Claude)
def to_anthropic(messages, tools):
    """OpenAI-shaped messages and tools -> (system, messages, tools) for the Anthropic Messages API"""
    system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
    out = []
    for m in messages:
        if m["role"] == "system": continue
        if m["role"] == "tool":
            block = {"type": "tool_result", "tool_use_id": m["tool_call_id"], "content": str(m["content"])}
            if out and out[-1]["role"] == "user" and isinstance(out[-1]["content"], list): out[-1]["content"].append(block)
            else: out.append({"role": "user", "content": [block]})
        elif m["role"] == "assistant" and m.get("tool_calls"):
            blocks = [{"type": "text", "text": m["content"]}] if m.get("content") else []
            for tc in m["tool_calls"]:
                blocks.append({"type": "tool_use", "id": tc["id"], "name": tc["function"]["name"],
                               "input": json.loads(tc["function"]["arguments"] or "{}")})
            out.append({"role": "assistant", "content": blocks})
        elif m["role"] == "user" and out and out[-1]["role"] == "user":       # two user turns in a row (a message sent while
            prev = out[-1]["content"]                                           # she was working): one turn, as Claude needs
            if isinstance(prev, str): prev = [{"type": "text", "text": prev}] if prev else []
            out[-1]["content"] = prev + [{"type": "text", "text": m.get("content") or ""}]
        else:
            out.append({"role": m["role"], "content": m.get("content") or ""})
    atools = [{"name": t["function"]["name"], "description": t["function"]["description"],
               "input_schema": t["function"]["parameters"]} for t in (tools or [])]
    return system, out, atools

def _anthropic(messages, tools):
    import accounts
    key = accounts.key()
    if not key: raise BrainError("There's no Claude account yet: Settings > Claude account > Add account (or pick another brain).")
    system, msgs, atools = to_anthropic(messages, tools)
    body = {"model": C.get("brain.cloud_model") or "claude-sonnet-5-5", "max_tokens": max(2048, C.get("brain.max_tokens", 2048)),
            "system": system, "messages": msgs, "stream": True, "temperature": C.get("brain.temperature", 0.6)}
    if atools: body["tools"] = atools
    resp = _post_stream("https://api.anthropic.com/v1/messages", body, {"x-api-key": key, "anthropic-version": "2023-06-01"})
    blocks, reason = {}, "stop"
    with resp:
        for data in sse_lines(resp):
            if _stop["now"]: reason = "stopped"; break
            try: ev = json.loads(data)
            except ValueError: continue
            t = ev.get("type")
            if t == "content_block_start":
                b = ev["content_block"]
                if b["type"] == "tool_use": blocks[ev["index"]] = {"id": b["id"], "name": b["name"], "args": ""}
            elif t == "content_block_delta":
                d = ev["delta"]
                if d["type"] == "text_delta": yield "text", d["text"]
                elif d["type"] == "input_json_delta" and ev["index"] in blocks: blocks[ev["index"]]["args"] += d["partial_json"]
            elif t == "message_delta":
                reason = {"end_turn": "stop", "tool_use": "tool_calls", "max_tokens": "length"}.get(ev["delta"].get("stop_reason"), reason)
            elif t == "error":
                raise BrainError(ev.get("error", {}).get("message", "Claude returned an error"))
    for i in sorted(blocks):
        b = blocks[i]
        yield "tool_call", {"id": b["id"], "name": b["name"], "args": json.loads(b["args"] or "{}")}
    yield "done", reason

def anthropic_look(image_b64, question):
    """Claude looks at a picture (JPEG, base64) and answers"""
    import accounts
    key = accounts.key()
    if not key: raise BrainError("There's no Claude account yet: Settings > Claude account > Add account (or pick another brain).")
    body = {"model": C.get("brain.cloud_model") or "claude-sonnet-5-5", "max_tokens": 1500,
            "messages": [{"role": "user", "content": [{"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": image_b64}},
                                                      {"type": "text", "text": question}]}]}
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "x-api-key": key, "anthropic-version": "2023-06-01"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r: d = json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise BrainError(f"Claude said no ({e.code}): {e.read().decode(errors='replace')[:300]}") from None
    return "".join(b.get("text", "") for b in d.get("content", []) if b.get("type") == "text").strip()
