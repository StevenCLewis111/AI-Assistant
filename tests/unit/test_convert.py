"""Converting real (generated) video, music and pictures: copying vs re-encoding, falling back from the graphics card,
shrinking to a size, gif clips, folders, cancelling, and never touching the original."""
import os, shutil, subprocess, time
import pytest
import config as C, router, jobs
from tools import convert as V

router.load_all()
pytestmark = pytest.mark.skipif(not (shutil.which("ffmpeg") or __import__("importlib").util.find_spec("imageio_ffmpeg")), reason="needs ffmpeg")

def ff(*args):
    subprocess.run([V.ffmpeg(), "-hide_banner", "-loglevel", "error", "-y", *args], check=True)

@pytest.fixture
def media(isolated):
    v = isolated / "Videos"; m = isolated / "Music"; p = isolated / "Pictures"
    for d in (v, m, p): d.mkdir(exist_ok=True)
    C.set("tools.allowed_folders", [str(isolated / x) for x in ("Videos", "Music", "Pictures", "Documents", "Downloads")])
    (v / "subs.srt").write_text("1\n00:00:00,500 --> 00:00:02,000\nHello\n")
    ff("-f", "lavfi", "-i", "testsrc=size=640x360:rate=25:duration=3", "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
       "-i", str(v / "subs.srt"), "-map", "0", "-map", "1", "-map", "2", "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-c:s", "srt", str(v / "Holiday.mkv"))
    ff("-f", "lavfi", "-i", "testsrc=size=320x240:rate=25:duration=2", "-f", "lavfi", "-i", "sine=duration=2",
       "-c:v", "mpeg4", "-c:a", "libmp3lame", str(v / "old.avi"))
    ff("-f", "lavfi", "-i", "sine=frequency=330:duration=3", "-metadata", "title=Test Song", "-metadata", "artist=Steve", str(m / "song.flac"))
    ff("-f", "lavfi", "-i", "sine=frequency=550:duration=2", str(m / "other.flac"))
    from PIL import Image
    Image.new("RGBA", (800, 600), (255, 0, 0, 128)).save(p / "logo.png")
    frames = [Image.new("RGB", (60, 40), c) for c in ("red", "green", "blue")]
    frames[0].save(p / "anim.gif", save_all=True, append_images=frames[1:], duration=100, loop=0)
    C.set("convert.use_gpu", False)
    return v, m, p

def test_mkv_to_mp4_copies_without_reencoding(media):
    v, m, p = media
    out = router.run("convert_file", {"path": str(v / "Holiday.mkv"), "to": "mp4"})
    assert "Holiday.mp4" in out and "copied without re-encoding" in out, out
    i = V.probe(str(v / "Holiday.mp4"))
    assert i["video"] == "h264" and i["audio"] == ["aac"] and i["subs"] and abs(i["duration"] - 3) < 0.3
    assert os.path.exists(v / "Holiday.mkv")                                              # original kept

def test_falls_back_from_the_graphics_card(media):
    v, m, p = media
    C.set("convert.use_gpu", True)                                                        # no Intel card on the test machine
    out = router.run("convert_file", {"path": str(v / "old.avi"), "to": "mp4"})
    assert "old.mp4" in out and ("on the processor" in out or "on the graphics card" in out), out
    assert V.probe(str(v / "old.mp4"))["video"] == "h264"

def test_audio_out_of_video_and_music_with_tags(media):
    v, m, p = media
    assert "Holiday.mp3" in router.run("convert_file", {"path": str(v / "Holiday.mkv"), "to": "mp3"})
    i = V.probe(str(v / "Holiday.mp3")); assert i["audio"] == ["mp3"] and not i["video"]
    router.run("convert_file", {"path": str(m / "song.flac"), "to": "m4a"})
    tags = subprocess.run([V.ffmpeg(), "-hide_banner", "-i", str(m / "song.m4a")], capture_output=True, text=True).stderr
    assert "Test Song" in tags and "Steve" in tags

def test_shrink_to_a_size(media):
    v, m, p = media
    ff("-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=30:duration=6", "-f", "lavfi", "-i", "anoisesrc=duration=6",
       "-c:v", "libx264", "-preset", "ultrafast", "-crf", "10", "-c:a", "aac", str(v / "big.mp4"))
    out = router.run("convert_file", {"path": str(v / "big.mp4"), "to": "mp4", "target_mb": "0.5"})
    small = v / "big (0 MB).mp4" if os.path.exists(v / "big (0 MB).mp4") else next(v.glob("big (*MB).mp4"))
    assert os.path.getsize(small) < 0.75 * 2**20 < os.path.getsize(v / "big.mp4"), out

def test_gif_clip(media):
    v, m, p = media
    out = router.run("convert_file", {"path": str(v / "Holiday.mkv"), "to": "gif", "start": "0:01", "seconds": "1.5"})
    from PIL import Image
    g = Image.open(next(v.glob("Holiday (clip).gif")))
    assert g.is_animated and g.n_frames >= 10, out

def test_pictures(media):
    v, m, p = media
    from PIL import Image
    assert "logo.jpg" in router.run("convert_file", {"path": str(p / "logo.png"), "to": "jpg"})
    j = Image.open(p / "logo.jpg"); assert j.mode == "RGB" and j.getpixel((5, 5))[1] > 100    # see-through became white-ish, not black
    router.run("convert_file", {"path": str(p / "logo.png"), "to": "webp", "max_size": "400"})
    assert Image.open(p / "logo.webp").size == (400, 300)
    router.run("convert_file", {"path": str(p / "logo.png"), "to": "ico"}); assert os.path.getsize(p / "logo.ico") > 0
    router.run("convert_file", {"path": str(p / "anim.gif"), "to": "webp"}); assert Image.open(p / "anim.webp").n_frames == 3

def test_never_overwrites(media):
    v, m, p = media
    router.run("convert_file", {"path": str(m / "song.flac"), "to": "mp3"}); router.run("convert_file", {"path": str(m / "song.flac"), "to": "mp3"})
    assert os.path.exists(m / "song.mp3") and os.path.exists(m / "song (2).mp3")

def test_whole_folder_asks_first(media):
    v, m, p = media
    seen = []
    out = router.run("convert_folder", {"folder": str(m), "to": "mp3"}, confirm=lambda q: seen.append(q) or True)
    assert "Convert 2 files" in seen[0] and "Converted (mp3)" in seen[0]
    job = jobs.recent(1)[0]; assert jobs.wait(job, 60) and job.status == "done", job.message
    assert sorted(os.listdir(m / "Converted (mp3)")) == ["other.mp3", "song.mp3"]
    assert "pressed No" in router.run("convert_folder", {"folder": str(m), "to": "wav"}, confirm=lambda q: False)

def test_cancel_a_long_one(media, monkeypatch):
    v, m, p = media
    ff("-f", "lavfi", "-i", "testsrc2=size=1920x1080:rate=30:duration=60", "-c:v", "libx264", "-preset", "ultrafast", str(v / "long.mp4"))
    def slow_plans(*a, **k): return [([], ["-map", "0:v:0", "-c:v", "libx264", "-preset", "veryslow", "-crf", "16"])]
    monkeypatch.setattr(V, "plans", slow_plans)
    monkeypatch.setattr(jobs, "wait", lambda job, s: False)                                 # don't wait: answer "started"
    out = router.run("convert_file", {"path": str(v / "long.mp4"), "to": "mkv"})
    assert "in the background" in out
    job = jobs.recent(1)[0]
    for _ in range(100):
        if job.status == "running" and job.proc: break
        time.sleep(0.05)
    assert "Stopped" in router.run("cancel_conversion", {"job": str(job.id)})
    job.done.wait(20)
    assert job.status == "cancelled" and not os.path.exists(v / "long.mkv")
    assert "cancelled" in router.run("conversion_status", {})

def test_refusals_and_info(media, tmp_path):
    v, m, p = media
    assert "no picture" in router.run("convert_file", {"path": str(m / "song.flac"), "to": "mp4"}) or "can't turn" in router.run("convert_file", {"path": str(m / "song.flac"), "to": "mp4"})
    assert "not allowed to use" in router.run("convert_file", {"path": str(tmp_path / "x.mp4"), "to": "mp3"})       # no one to ask
    assert "can't make .xyz" in router.run("convert_file", {"path": str(m / "song.flac"), "to": "xyz"})
    info = router.run("media_info", {"path": str(v / "Holiday.mkv")})
    assert "0:03 long" in info and "640x360" in info and "1 subtitle" in info
    assert "800x600" in router.run("media_info", {"path": str(p / "logo.png")})
