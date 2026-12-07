"""0.12.30: old conversations can be opened again, and unfinished conversions carry on after a restart"""
import os, sys, json
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "core"), os.path.join(HERE, "tools")]
import history, jobs


def test_list_open_and_delete_conversations(tmp_path):
    history.use(str(tmp_path / "h.db")); old = history.current()
    try:
        history.open_session("a"); history.add("user", "sort my cartoons"); history.add("assistant", "Done.")
        history.open_session("b"); history.add("user", "convert Holiday.mkv"); history.add("actions", "[]"); history.add("assistant", "Started.")
        s = history.sessions()
        assert [x["id"] for x in s] == ["b", "a"] and s[0]["title"] == "convert Holiday.mkv" and s[0]["count"] == 2
        history.open_session("a")                                     # carrying on: new messages join it, the brain sees it
        history.add("user", "and the adult ones?")
        assert [m["content"] for m in history.recent(10)] == ["sort my cartoons", "Done.", "and the adult ones?"]
        assert history.last_session() == "a"
        history.delete_session("b"); assert [x["id"] for x in history.sessions()] == ["a"]
    finally: history.open_session(old)


def test_unfinished_jobs_are_written_down_and_given_back(tmp_path, monkeypatch):
    monkeypatch.setattr(jobs, "_pending_path", lambda: str(tmp_path / "pending.json"))
    import threading
    go = threading.Event()
    j = jobs.submit("Holiday.mkv → mp4", lambda job: go.wait(5), resume={"fn": "convert_file", "src": "x.mkv", "to": "mp4", "args": {}})
    saved = json.load(open(tmp_path / "pending.json"))
    assert saved[0]["fn"] == "convert_file" and saved[0]["title"] == "Holiday.mkv → mp4"
    go.set(); jobs.wait(j, 5)
    assert json.load(open(tmp_path / "pending.json")) == []            # finished: not started again
    json.dump([{"fn": "convert_folder", "folder": "F:/x", "to": "mp4"}], open(tmp_path / "pending.json", "w"))
    assert jobs.pending()[0]["folder"] == "F:/x" and jobs.pending() == []   # handed back once


def test_folder_skips_files_already_done(tmp_path, monkeypatch):
    import convert
    d = tmp_path / "Season 1"; d.mkdir()
    for n in ("E01.avi", "E02.avi", "E03.avi"): (d / n).write_bytes(b"x")
    out = d / "Converted (mp4)"; out.mkdir(); (out / "E01.mp4").write_bytes(b"done")
    (out / "E02.converting.mp4").write_bytes(b"half")                   # cut off by a restart: done again
    done = []
    monkeypatch.setattr(convert, "convert_one", lambda job, p, to, q, share, dst, height=None: done.append(os.path.basename(dst)) or (dst, "ok"))
    monkeypatch.setattr(jobs, "_pending_path", lambda: str(tmp_path / "pending.json"))
    j = convert._start_folder(str(d), [str(d / n) for n in ("E01.avi", "E02.avi", "E03.avi")], "mp4", "normal")
    jobs.wait(j, 5)
    assert done == ["E02.mp4", "E03.mp4"] and "1 were already done" in j.message


def test_half_made_file_has_its_own_name():
    import convert
    assert convert.partial_path(r"F:\Videos\Holiday.mp4") == r"F:\Videos\Holiday.converting.mp4"


def test_closing_keeps_the_list():
    src = open(os.path.join(HERE, "core", "jobs.py"), encoding="utf-8").read()
    assert "if _stopping: return" in src and "atexit.register(shutdown)" in src
    win = open(os.path.join(HERE, "ui", "chat_window.py"), encoding="utf-8").read()
    assert "jobs.shutdown()" in win and "convert.resume_pending()" in win and "history.last_session()" in win
