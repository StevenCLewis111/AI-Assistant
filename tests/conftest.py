"""Shared test set-up: the project's folders on the path, and settings/history kept in a temporary folder."""
import os, sys, pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for sub in ("", "core", "ui"):
    p = os.path.join(ROOT, sub)
    if p not in sys.path: sys.path.insert(0, p)

import config as C, history

@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "SETTINGS_FILE", str(tmp_path / "settings.json"))
    monkeypatch.setattr(C, "ENV_FILE", str(tmp_path / ".env"))
    C.load()
    home = tmp_path / "home"; (home / "Documents").mkdir(parents=True); (home / "Downloads").mkdir()
    C.set("tools.allowed_folders", [str(home / "Documents"), str(home / "Downloads")]); C.set("tools.access", "listed")   # tests stay inside their own folders
    C.set("brain.think_mode", {C.get("brain.model"): "none"})        # the test brain is known not to think out loud
    history.use(str(tmp_path / "history.db")); history.clear_session()
    from tools import organize                                    # the move history (for Undo) too
    monkeypatch.setattr(organize, "_log_path", lambda: str(tmp_path / "moves.jsonl"))
    from tools import everyday                                    # memory and reminders too
    monkeypatch.setattr(everyday, "_mem_path", lambda: str(tmp_path / "memory.json"))
    monkeypatch.setattr(everyday, "_rem_path", lambda: str(tmp_path / "reminders.json"))
    import phone_server                                           # the 3D model goes in the test folder, not the app
    monkeypatch.setattr(phone_server, "MODEL", str(tmp_path / "avatar" / "scarlett.glb"))
    from tools import media                                       # looked-up titles too (never the app's own logs folder)
    monkeypatch.setattr(media, "_cache_path", lambda: str(tmp_path / "media_cache.json")); media._cache = None
    from tools import library                                     # her catalog and its covers
    monkeypatch.setattr(library, "_db_path", lambda: str(tmp_path / "library.db"))
    monkeypatch.setattr(library, "covers_dir", lambda: str(tmp_path / "covers"))
    from tools import title_index                                 # her list of every movie and show (none in tests unless made)
    monkeypatch.setattr(title_index, "_path", lambda: str(tmp_path / "titles.db"))
    from tools import name_tags                                   # uploader names she learned (kept in each test's own settings)
    name_tags._learned = None
    import cleanup                                                # which kinds of leftovers you tick on the Delete list
    monkeypatch.setattr(cleanup, "_prefs_path", lambda: str(tmp_path / "cleanup_prefs.json"))
    import learn                                                  # what she learned from your edits on the Review page
    monkeypatch.setattr(learn, "_path", lambda: str(tmp_path / "learned_edits.json"))
    import jobs                                                   # unfinished conversions are written down here, not in the app
    monkeypatch.setattr(jobs, "_pending_path", lambda: str(tmp_path / "pending_jobs.json"))
    yield home
    media._cache = None
