"""0.12.36: put checked converted copies where the originals were; originals to the delete folder"""
import os, sys, shutil, subprocess
import pytest
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "core"), os.path.join(HERE, "tools")]
import router
from tools import swap, convert as V

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")

def vid(p, secs):
    p.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc=size=320x240:rate=10:duration={secs}", "-c:v", "mpeg4", str(p)], check=True)


def test_checked_copies_replace_originals(isolated, monkeypatch):
    monkeypatch.setattr(V, "ffmpeg", lambda: "ffmpeg")
    c = isolated / "Documents" / "Cartoons"; bin_ = isolated / "Documents" / "Delete"
    vid(c / "Family" / "Bolt.avi", 6); vid(c / "Converted (mp4)" / "Family" / "Bolt.mp4", 6)
    vid(c / "Family" / "Elemental.mkv", 6); vid(c / "Converted (mp4)" / "Family" / "Elemental.mp4", 6)
    vid(c / "Converted (mp4)" / "Family" / "Elemental (2).mp4", 6)
    vid(c / "Family" / "Cars.avi", 6); vid(c / "Converted (mp4)" / "Family" / "Cars.mp4", 2)       # cut short: fails
    seen = {}
    def confirm(q):
        rv = router.asking(); seen["skip"] = {os.path.basename(r["src"]) for r in rv.rows if r["skip"]}; return True
    out = router.run("replace_with_converted", {"folder": str(c), "delete_to": str(bin_)}, confirm)
    assert "Done" in out, out
    assert seen["skip"] == {"Cars.mp4", "Cars.avi"}
    assert (c / "Family" / "Bolt.mp4").exists() and (c / "Family" / "Elemental.mp4").exists()
    assert (bin_ / "Cartoons" / "Family" / "Bolt.avi").exists() and (bin_ / "Duplicate copies" / "Elemental (2).mp4").exists()
    assert (c / "Family" / "Cars.avi").exists() and not (c / "Family" / "Cars.mp4").exists()      # kept: its copy failed
