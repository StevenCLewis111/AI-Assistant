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
import json, urllib.request, urllib.error
import config as C, logs

log = logs.get(__name__)
_stop = {"now": False}

class BrainError(RuntimeError): pass

def stop(): _stop["now"] = True          # the Stop button: the current answer ends at the next piece

def describe():
    e = C.get("brain.engine")
    return {"ollama": f"{C.get('brain.model')} on this PC (Ollama)", "llama": "llama-server (local)",
            "openai": "OpenAI-compatible service", "anthropic": "Claude (cloud)"}.get(e, e)

def _endpoint():
    e = C.get("brain.engine")
    if e == "ollama":
        import local_ai
        if not local_ai.running(): local_ai.start()
        return C.get("brain.ollama_url").rstrip("/"), ""
    if e == "llama": return C.get("brain.url").rstrip("/"), ""
    if e == "openai": return C.get("brain.url").rstrip("/"), C.env("OPENAI_API_KEY")
    raise BrainError(f"Unknown engine {e!r} (settings brain.engine)")

def chat(messages, tools=None):
    _stop["now"] = False
    if C.get("brain.engine") == "anthropic":
        yield from _anthropic(messages, tools)
    else:
        yield from _openai(messages, tools)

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
            "temperature": C.get("brain.temperature", 0.6), "max_tokens": C.get("brain.max_tokens", 1024)}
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
        else:
            out.append({"role": m["role"], "content": m.get("content") or ""})
    atools = [{"name": t["function"]["name"], "description": t["function"]["description"],
               "input_schema": t["function"]["parameters"]} for t in (tools or [])]
    return system, out, atools

def _anthropic(messages, tools):
    key = C.env("ANTHROPIC_API_KEY")
    if not key: raise BrainError("No ANTHROPIC_API_KEY in config/.env")
    system, msgs, atools = to_anthropic(messages, tools)
    body = {"model": C.get("brain.model") or "claude-sonnet-5-5", "max_tokens": C.get("brain.max_tokens", 1024),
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
