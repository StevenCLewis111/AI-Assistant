"""Claude accounts (pick one, switch, remove; keys only in .env) and the free low-memory Ollama settings."""
import os, json
import pytest
import accounts, brain, local_ai, router
import config as C

router.load_all()

def test_an_old_single_key_becomes_an_account():
    C.set_env("ANTHROPIC_API_KEY", "sk-ant-old-key-1234567890")
    assert accounts.all() == [{"name": "My account", "key": "ANTHROPIC_API_KEY"}]
    assert accounts.key() == "sk-ant-old-key-1234567890"

def test_add_switch_and_remove_accounts(monkeypatch):
    monkeypatch.setattr(accounts, "check", lambda k, timeout=15: (True, ""))
    accounts.add("Personal", "sk-ant-personal-aaaaaaaaaa"); accounts.add("Work", "sk-ant-work-bbbbbbbbbbbb")
    assert [a["name"] for a in accounts.all()] == ["Personal", "Work"] and accounts.key() == "sk-ant-work-bbbbbbbbbbbb"
    assert "sk-ant" not in json.dumps(C.get("claude"))                          # keys never go in settings.json
    accounts.use("personal"); assert accounts.key() == "sk-ant-personal-aaaaaaaaaa"
    C.set("brain.engine", "anthropic"); assert "Personal" in brain.describe()
    accounts.remove("Personal"); assert accounts.active()["name"] == "Work" and C.env("ANTHROPIC_KEY_PERSONAL") == ""
    with pytest.raises(accounts.AccountError): accounts.use("Nope")

def test_a_bad_key_is_not_saved():
    with pytest.raises(accounts.AccountError, match="sk-ant-"): accounts.add("Oops", "hello")
    assert accounts.all() == []

def test_she_can_switch_accounts_when_asked(monkeypatch):
    monkeypatch.setattr(accounts, "check", lambda k, timeout=15: (True, ""))
    accounts.add("Personal", "sk-ant-personal-aaaaaaaaaa"); accounts.add("Work", "sk-ant-work-bbbbbbbbbbbb")
    assert "(in use)" in router.run("list_claude_accounts", {}) and "Work  (in use)" in router.run("list_claude_accounts", {})
    out = router.run("use_claude_account", {"name": "Personal", "make_brain": True})
    assert "Personal" in out and C.get("brain.engine") == "anthropic" and accounts.key().startswith("sk-ant-personal")
    names = [s["function"]["name"] for s in router.pick("switch to my work claude account")]
    assert "use_claude_account" in names

def test_no_account_is_explained():
    C.set("brain.engine", "anthropic")
    with pytest.raises(brain.BrainError, match="Add account"): list(brain.chat([{"role": "user", "content": "hi"}]))

# ---------------------------------------------------------------- using less graphics memory
def test_low_memory_settings_go_to_ollama(monkeypatch):
    monkeypatch.delenv("OLLAMA_KV_CACHE_TYPE", raising=False); monkeypatch.setenv("OLLAMA_FLASH_ATTENTION", "0")   # yours wins
    env = local_ai.memory_env()
    assert env == {"OLLAMA_MAX_LOADED_MODELS": "1", "OLLAMA_KV_CACHE_TYPE": "q8_0"}
    C.set("brain.low_memory", False); assert local_ai.memory_env() == {}

def test_ollama_is_restarted_once_to_use_them(monkeypatch):
    state = {"up": True, "starts": [], "stops": 0}
    monkeypatch.setattr(local_ai, "running", lambda: state["up"])
    def stop(wait=15): state["stops"] += 1; state["up"] = False; return True
    def start(wait=30): state["starts"].append(dict(local_ai.memory_env())); state["up"] = True; return True
    monkeypatch.setattr(local_ai, "stop_ollama", stop); monkeypatch.setattr(local_ai, "start", start)
    monkeypatch.setattr(local_ai, "remember_for_windows", lambda: None)
    assert local_ai.apply_memory_settings() is True and state["stops"] == 1 and len(state["starts"]) == 1
    assert local_ai.apply_memory_settings() is False and state["stops"] == 1              # only once

def test_old_settings_get_the_smaller_context():
    assert C._upgrade({"brain": {"context": 12288}})["brain"]["context"] == 8192
    assert C._upgrade({"brain": {"context": 4096}})["brain"]["context"] == 4096
