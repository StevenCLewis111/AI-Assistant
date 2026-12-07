"""0.12.29: each conversion shows in the conversation with the file, its folder and a live load bar"""
import os, sys, types
import pytest
pytest.importorskip("tkinter")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "core"), os.path.join(HERE, "ui"), os.path.join(HERE, "tools")]


def _job(**kw):
    j = types.SimpleNamespace(id=7, title="Holiday.mkv → mp4", status="running", percent=42.0, message="", result=None,
                              src=r"F:\Videos\Movies\Holiday (2006)\Holiday.mkv", dst=r"F:\Videos\Movies\Holiday (2006)\Holiday.mp4",
                              file_n=1, file_count=1, file_pct=42.0, progress_text=lambda: "42% · 4.2× real time")
    j.__dict__.update(kw); return j


def test_running_block_names_file_folder_and_bar():
    import chat_window as W
    t = W.ChatWindow._job_text(None, _job())
    assert "Converting Holiday.mkv → mp4" in t
    assert r"from F:\Videos\Movies\Holiday (2006)" in t
    assert "[" + "█" * 10 in t and "░" in t and "42%" in t


def test_folder_job_says_which_file():
    import chat_window as W
    t = W.ChatWindow._job_text(None, _job(file_n=3, file_count=12, percent=20.0, file_pct=50.0))
    assert "file 3 of 12" in t and "20% of all" in t


def test_finished_block_says_where_it_went():
    import chat_window as W
    t = W.ChatWindow._job_text(None, _job(status="done", message="Holiday.mp4, 1.4 GB."))
    assert t.startswith("✓ Converted") and r"in F:\Videos\Movies\Holiday (2006)" in t


def test_waiting_job_says_what_it_waits_for():
    import chat_window as W
    t = W.ChatWindow._job_text(None, _job(status="waiting"))
    assert t.startswith("⏸ Waiting to convert")


def test_her_brain_is_not_other_programs():
    import speed
    assert "ollama.exe" in speed.BRAIN_PROGRAMS and "ollama_llama_server.exe" in speed.BRAIN_PROGRAMS
    src = open(os.path.join(HERE, "core", "speed.py"), encoding="utf-8").read()
    assert "pids_named(BRAIN_PROGRAMS)" in src


def test_gpu_all_the_way_tried_first():
    import convert
    info = {"duration": 100.0, "video": "hevc", "width": 1920, "height": 1080, "fps": 24, "audio": ["dts"], "channels": [6],
            "subs": [], "cover": False, "bitrate": 0}
    tries = convert.plans("a.mkv", "a.mp4", "mp4", info, "normal", codec="h264", gpu=True)
    assert tries[0][0][:4] == ["-hwaccel", "qsv", "-hwaccel_output_format", "qsv"] and "h264_qsv" in tries[0][1]
    assert "h264_qsv" in tries[1][1] and "libx264" in tries[-1][1]


def test_convert_one_records_the_file():
    src = open(os.path.join(HERE, "tools", "convert.py"), encoding="utf-8").read()
    assert "job.src, job.dst, job.file_n, job.file_count" in src and "job.file_pct = v" in src
