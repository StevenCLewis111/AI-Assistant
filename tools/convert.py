"""
convert.py: Scarlett converts files: video, music and pictures.

    video     mp4 mkv webm mov avi m4v (+ gif clips)    "Convert Holiday.mkv to mp4", "make it smaller to send", "shrink to 25 MB"
    music     mp3 m4a aac flac wav ogg opus             "convert my FLAC folder to mp3", "get the audio out of this video"
    pictures  jpg png webp bmp tiff ico gif pdf (iPhone HEIC in)   "turn these HEIC photos into jpg", "resize to 1920"

How it keeps things safe and quick
    - The original is never changed or overwritten; the new file goes next to it (a taken name gets " (2)").
    - Changing only the container (mkv -> mp4) copies the streams without re-encoding: seconds, no quality lost.
    - Video encoding uses the Intel Arc graphics card (Quick Sync) when it can, and falls back to the processor.
    - Video and music run in the background (one at a time); she tells you when each is done. Pictures are instant.

The converter is FFmpeg: the copy bundled with the imageio-ffmpeg add-on (installed by setup.bat), or your own
(settings convert.ffmpeg, or ffmpeg on the PATH).
"""
import os, re, fnmatch, shutil, subprocess, tempfile
import config as C, logs, jobs
from router import tool, Skip
from tools.safe_paths import resolve, NotAllowed

log = logs.get(__name__)
NO_WINDOW = 0x08000000 if os.name == "nt" else 0
VIDEO = {"mp4", "mkv", "webm", "mov", "avi", "m4v", "wmv", "flv", "mpg", "mpeg", "ts", "m2ts", "3gp", "ogv"}
AUDIO = {"mp3", "m4a", "aac", "flac", "wav", "ogg", "opus", "wma", "aiff", "aif", "alac", "amr"}
IMAGE = {"jpg", "jpeg", "png", "webp", "bmp", "tif", "tiff", "ico", "gif", "heic", "heif", "pdf"}
VIDEO_OUT = {"mp4", "mkv", "webm", "mov", "avi", "m4v", "gif"}
AUDIO_OUT = {"mp3", "m4a", "aac", "flac", "wav", "ogg", "opus"}
IMAGE_OUT = {"jpg", "jpeg", "png", "webp", "bmp", "tif", "tiff", "ico", "gif", "pdf"}
PIL_FORMAT = {"jpg": "JPEG", "jpeg": "JPEG", "png": "PNG", "webp": "WEBP", "bmp": "BMP", "tif": "TIFF", "tiff": "TIFF", "ico": "ICO",
              "gif": "GIF", "pdf": "PDF"}
CRF = {"best": 18, "normal": 22, "small": 28}

class ConvertError(RuntimeError): pass

def ext(p): return os.path.splitext(p)[1].lower().lstrip(".")

# ---------------------------------------------------------------- finding FFmpeg and reading files
def ffmpeg():
    p = C.get("convert.ffmpeg") or shutil.which("ffmpeg")
    if p and (os.path.exists(p) or shutil.which(p)): return p
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        raise ConvertError("The converter (FFmpeg) isn't installed yet. Run setup.bat once to add it.")

def probe(path):
    """what's inside a media file: dict(duration s, video codec, width, height, audio codecs, subtitle codecs, cover)"""
    r = subprocess.run([ffmpeg(), "-hide_banner", "-i", path], capture_output=True, text=True, errors="replace", creationflags=NO_WINDOW)
    t = r.stderr
    info = {"duration": 0.0, "video": None, "width": 0, "height": 0, "fps": 0.0, "audio": [], "subs": [], "cover": False, "bitrate": 0}
    m = re.search(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)", t)
    if m: info["duration"] = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    m = re.search(r"bitrate: (\d+) kb/s", t)
    if m: info["bitrate"] = int(m.group(1))
    for line in t.splitlines():
        s = re.search(r"Stream #\S+: (Video|Audio|Subtitle): (\w+)", line)
        if not s: continue
        kind, codec = s.group(1), s.group(2)
        if kind == "Video":
            if "attached pic" in line: info["cover"] = True; continue
            if info["video"] is None:
                info["video"] = codec
                d = re.search(r", (\d{2,5})x(\d{2,5})", line)
                if d: info["width"], info["height"] = int(d.group(1)), int(d.group(2))
                f = re.search(r"([\d.]+) fps", line)
                if f: info["fps"] = float(f.group(1))
        elif kind == "Audio": info["audio"].append(codec)
        else: info["subs"].append(codec)
    if info["video"] is None and not info["audio"] and "Invalid data" in t: raise ConvertError(f"{os.path.basename(path)} isn't a video or music file I can read.")
    return info

def _num(v, default=None):
    try: return float(str(v).lower().replace("mb", "").replace("s", "").strip()) if str(v).strip() else default
    except ValueError: return default

def out_path(src, to, folder=None, tag=""):
    from tools.organize import unique
    stem = os.path.splitext(os.path.basename(src))[0]
    if ext(src) == to and not tag: tag = " (converted)"
    return unique(os.path.join(folder or os.path.dirname(src), f"{stem}{tag}.{to}"))

# ---------------------------------------------------------------- building FFmpeg commands
TEXT_SUBS = {"subrip", "srt", "ass", "ssa", "mov_text", "webvtt", "text"}

def plans(src, dst, to, info, quality="normal", start=None, seconds=None, target_mb=None, codec="", gpu=None):
    """the FFmpeg commands to try, best first (e.g. graphics card, then processor). Each is a list of arguments after -i."""
    gpu = C.get("convert.use_gpu", True) if gpu is None else gpu
    q = quality if quality in CRF else "normal"
    pre = (["-ss", str(start)] if start else [])
    post = (["-t", str(seconds)] if seconds else [])
    meta = ["-map_metadata", "0"]
    if to in AUDIO_OUT:
        if not info["audio"]: raise ConvertError(f"{os.path.basename(src)} has no sound to convert.")
        a = {"mp3": ["-c:a", "libmp3lame", "-q:a", {"best": "0", "normal": "2", "small": "5"}[q]],
             "m4a": ["-c:a", "aac", "-b:a", {"best": "256k", "normal": "192k", "small": "128k"}[q]],
             "aac": ["-c:a", "aac", "-b:a", {"best": "256k", "normal": "192k", "small": "128k"}[q]],
             "flac": ["-c:a", "flac"], "wav": ["-c:a", "pcm_s16le"],
             "ogg": ["-c:a", "libvorbis", "-q:a", {"best": "7", "normal": "5", "small": "3"}[q]],
             "opus": ["-c:a", "libopus", "-b:a", {"best": "192k", "normal": "128k", "small": "96k"}[q]]}[to]
        cover = ["-map", "0:v:0", "-c:v", "copy", "-disposition:v", "attached_pic"] if info["cover"] and to in ("mp3", "m4a", "flac") else []
        return [(pre, ["-map", "0:a:0"] + cover + a + meta + post + (["-vn"] if not cover else []) + (["-id3v2_version", "3"] if to == "mp3" else []))]
    if not info["video"]: raise ConvertError(f"{os.path.basename(src)} has no picture, so it can't become a {to} video. Try mp3 or m4a.")
    if to == "gif":
        w = {"best": 640, "normal": 480, "small": 360}[q]
        vf = f"fps={12 if q != 'best' else 15},scale='min({w},iw)':-2:flags=lanczos,split[a][b];[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4"
        return [(pre or ["-ss", "0"], ["-t", str(seconds or 6), "-vf", vf, "-loop", "0", "-an"])]
    acodecs = set(info["audio"])
    trimming = bool(start or seconds)
    # 1) only the container changes: copy the streams (fast, no quality lost)
    if q == "normal" and not target_mb and not codec and not trimming:
        if to == "mkv":
            return [(pre, ["-map", "0", "-c", "copy"] + post), *plans(src, dst, to, info, "normal", start, seconds, target_mb, "h264", gpu)]
        if to in ("mp4", "m4v", "mov") and info["video"] in ("h264", "hevc", "av1") and acodecs <= {"aac", "mp3", "ac3", "eac3", "alac"}:
            subs = ["-map", "0:s?", "-c:s", "mov_text"] if info["subs"] and set(info["subs"]) <= TEXT_SUBS else []
            tag = ["-tag:v", "hvc1"] if info["video"] == "hevc" else []
            return [(pre, ["-map", "0:v:0", "-map", "0:a?", "-c", "copy"] + subs + tag + ["-movflags", "+faststart"] + post),
                    *plans(src, dst, to, info, "normal", start, seconds, target_mb, "h264", gpu)]
    # 2) re-encode
    scale, vb = None, None
    if target_mb:
        dur = max(1.0, (float(seconds) if seconds else info["duration"]) or 1.0)
        total = target_mb * 8 * 1024 * 1024 * 0.94 / dur                # bits per second we can afford
        vb = max(150_000, total - 128_000)
        scale = 1920 if vb > 5_000_000 else 1280 if vb > 1_800_000 else 854 if vb > 700_000 else 640
    elif q == "small": scale = 1280
    vf = ["-vf", f"scale='min({scale},iw)':-2"] if scale and info["width"] > scale else []
    if to == "webm":
        v = ["-c:v", "libvpx-vp9", "-row-mt", "1", "-deadline", "good", "-cpu-used", "4" if q != "best" else "2"]
        v += ["-b:v", str(int(vb)), "-maxrate", str(int(vb * 1.4)), "-bufsize", str(int(vb * 2))] if vb else ["-crf", str(CRF[q] + 10), "-b:v", "0"]
        return [(pre, ["-map", "0:v:0", "-map", "0:a:0?"] + vf + v + ["-c:a", "libopus", "-b:a", "128k"] + meta + post)]
    codec = (codec or "h264").lower().replace("h.264", "h264").replace("h265", "hevc").replace("h.265", "hevc").replace("x265", "hevc")
    if codec not in ("h264", "hevc", "av1"): codec = "h264"
    audio = ["-c:a", "aac", "-b:a", "128k" if (q == "small" or target_mb) else "160k"] if info["audio"] else []
    common_after = audio + meta + (["-movflags", "+faststart"] if to in ("mp4", "m4v", "mov") else []) + post
    maps = ["-map", "0:v:0", "-map", "0:a:0?"]
    rate = (["-b:v", str(int(vb)), "-maxrate", str(int(vb * 1.5)), "-bufsize", str(int(vb * 2))] if vb else [])
    out = []
    if gpu:                                                            # Intel Quick Sync on the Arc A380
        enc = {"h264": "h264_qsv", "hevc": "hevc_qsv", "av1": "av1_qsv"}[codec]
        quality_args = rate or ["-global_quality", str(CRF[q] + (2 if codec != "h264" else 0))]
        out.append((pre, maps + vf + ["-c:v", enc, "-preset", "slow" if q == "best" else "medium"] + quality_args
                    + (["-tag:v", "hvc1"] if codec == "hevc" and to in ("mp4", "m4v", "mov") else []) + common_after))
    sw = {"h264": ["-c:v", "libx264", "-pix_fmt", "yuv420p"],
          "hevc": ["-c:v", "libx265", "-tag:v", "hvc1"] if to in ("mp4", "m4v", "mov") else ["-c:v", "libx265"],
          "av1": ["-c:v", "libaom-av1", "-cpu-used", "8", "-row-mt", "1"]}[codec]
    preset = [] if codec == "av1" else ["-preset", "slow" if q == "best" else "veryfast"]
    soft_q = rate or (["-crf", str(CRF[q] + {"h264": 0, "hevc": 4, "av1": 10}[codec])] + (["-b:v", "0"] if codec == "av1" else []))
    out.append((pre, maps + vf + sw + preset + soft_q + common_after))
    return out

def run_ffmpeg(job, src, dst, attempts, duration, progress=None):
    """try each command until one works; progress(percent) hears how far along it is. Returns a note on how it was done."""
    progress = progress or (lambda v: setattr(job, "percent", v))
    last = ""
    for i, (pre, args) in enumerate(attempts):
        job.check()
        cmd = [ffmpeg(), "-hide_banner", "-nostdin", "-y", "-loglevel", "error", "-progress", "pipe:1", "-nostats"] + pre + ["-i", src] + args + [dst]
        log.info("ffmpeg try %d: %s", i + 1, " ".join(cmd[1:])[:600])
        errf = tempfile.TemporaryFile()
        job.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=errf, text=True, creationflags=NO_WINDOW)
        for line in job.proc.stdout:
            if line.startswith("out_time_us=") and duration:
                try: progress(min(99.0, int(line.split("=")[1]) / 1e6 / duration * 100))
                except ValueError: pass
        code = job.proc.wait(); errf.seek(0); last = errf.read().decode(errors="replace").strip()[-800:]; errf.close()
        if job.cancelled:
            _rm(dst); raise jobs.Cancelled()
        if code == 0 and os.path.exists(dst) and os.path.getsize(dst) > 0:
            progress(100.0)
            how = " ".join(args)
            return "copied without re-encoding" if "-c copy" in how else ("on the graphics card" if "_qsv" in how else "on the processor")
        _rm(dst); log.warning("ffmpeg try %d failed: %s", i + 1, last)
    raise ConvertError("The conversion didn't work: " + (last.splitlines()[-1] if last else "FFmpeg gave no reason"))

def _rm(p):
    try: os.remove(p)
    except OSError: pass

def _size(n): return f"{n / 2**20:.1f} MB" if n >= 2**20 else f"{n / 1024:.0f} KB"

# ---------------------------------------------------------------- pictures (instant, no FFmpeg)
def convert_image(src, dst, to, quality="normal", max_size=None):
    from PIL import Image, ImageOps
    try:
        import pillow_heif; pillow_heif.register_heif_opener()
    except ImportError:
        if ext(src) in ("heic", "heif"): raise ConvertError("Reading iPhone HEIC photos needs the pillow-heif add-on: run setup.bat once.")
    img = Image.open(src)
    animated = getattr(img, "is_animated", False) and to in ("gif", "webp")
    frames = []
    if animated:
        from PIL import ImageSequence
        frames = [f.copy() for f in ImageSequence.Iterator(img)]
    else:
        img = ImageOps.exif_transpose(img)
    def fit(im):
        if max_size: im.thumbnail((int(max_size), int(max_size)), Image.LANCZOS)
        if to in ("jpg", "jpeg", "pdf", "bmp") and im.mode not in ("RGB", "L"):
            bg = Image.new("RGB", im.size, "white")
            rgba = im.convert("RGBA"); bg.paste(rgba, mask=rgba.split()[3]); im = bg
        return im
    opts = {}
    if to in ("jpg", "jpeg"): opts = {"quality": {"best": 95, "normal": 90, "small": 78}.get(quality, 90), "optimize": True}
    if to == "webp": opts = {"quality": {"best": 95, "normal": 85, "small": 70}.get(quality, 85), "method": 5}
    if to == "png": opts = {"optimize": True}
    if to == "ico": opts = {"sizes": [(s, s) for s in (16, 24, 32, 48, 64, 128, 256)]}
    exif = img.info.get("exif") if to in ("jpg", "jpeg", "webp") and not max_size else None
    if exif: opts["exif"] = exif
    if animated:
        frames = [fit(f) for f in frames]
        frames[0].save(dst, PIL_FORMAT[to], save_all=True, append_images=frames[1:], loop=0, duration=img.info.get("duration", 80), **opts)
    else:
        fit(img).save(dst, PIL_FORMAT[to], **opts)
    return dst

def kind_of(path):
    e = ext(path)
    return "image" if e in IMAGE and e not in ("gif",) else "video" if e in VIDEO or e == "gif" else "audio" if e in AUDIO else None

def can_make(src, to):
    k = kind_of(src)
    if to in IMAGE_OUT and (k == "image" or (ext(src) == "gif" and to in ("webp", "png", "jpg", "jpeg"))): return "image"
    if to in AUDIO_OUT and k in ("audio", "video"): return "media"
    if to in VIDEO_OUT and k == "video": return "media"
    return None

# ---------------------------------------------------------------- the work for one file (used by single and folder jobs)
def convert_one(job, src, to, quality, start=None, seconds=None, target_mb=None, codec="", max_size=None, folder=None, share=(0, 1)):
    how = can_make(src, to)
    if not how: raise ConvertError(f"I can't turn a .{ext(src)} file into .{to}.")
    tag = f" ({int(target_mb)} MB)" if target_mb else (" (small)" if quality == "small" and ext(src) == to else "")
    if to == "gif" and ext(src) != "gif": tag = " (clip)"
    dst = out_path(src, to, folder, tag)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if how == "image":
        convert_image(src, dst, to, quality, max_size); return dst, "done"
    info = probe(src)
    dur = min(info["duration"] or 0, float(seconds)) if seconds else info["duration"]
    if to == "gif": dur = float(seconds or 6)
    base, part = share
    def setp(v): job.percent = (base + v / 100) / part * 100              # this file's share of the whole job
    how_done = run_ffmpeg(job, src, dst, plans(src, dst, to, info, quality, start, seconds, target_mb, codec), dur, setp)
    return dst, how_done

# ---------------------------------------------------------------- skills
SPEC = {"type": "object", "properties": {
    "path": {"type": "string", "description": "Full path of the file to convert"},
    "to": {"type": "string", "description": "The new type: mp4 mkv webm mov avi gif | mp3 m4a flac wav ogg opus | jpg png webp bmp tiff ico pdf"},
    "quality": {"type": "string", "enum": ["normal", "best", "small"], "description": "small = smaller file (for sending), best = highest quality"},
    "target_mb": {"type": "string", "description": "Optional: make a video about this many MB (e.g. 25 for Discord, 16 for WhatsApp)"},
    "start": {"type": "string", "description": "Optional: start at this second (or 1:23) - for clips and gifs"},
    "seconds": {"type": "string", "description": "Optional: only this many seconds - for clips and gifs"},
    "codec": {"type": "string", "enum": ["", "h264", "hevc", "av1"], "description": "Optional video codec: h264 plays everywhere (default), hevc/av1 are smaller"},
    "max_size": {"type": "string", "description": "Optional for pictures: longest side in pixels, e.g. 1920"}},
    "required": ["path", "to"]}

def _secs(v):
    if not v or not str(v).strip(): return None
    parts = [float(x) for x in str(v).strip().split(":")]
    s = 0.0
    for x in parts: s = s * 60 + x
    return s

@tool("convert_file", "Convert a video, song or picture into another type (new file next to the original; the original is kept). "
      "Also: get the sound out of a video (to=mp3), make a smaller copy to send (quality=small or target_mb), a gif clip (to=gif).", SPEC)
def convert_file(path, to, quality="normal", target_mb="", start="", seconds="", codec="", max_size=""):
    try: src = resolve(path)
    except NotAllowed as e: return str(e)
    if not os.path.isfile(src): return f"{src} isn't a file."
    to = to.lower().strip().lstrip(".").replace("jpeg", "jpg").replace("tif", "tiff").replace("tifff", "tiff")
    if to not in VIDEO_OUT | AUDIO_OUT | IMAGE_OUT: return f"I can't make .{to} files. Video: mp4 mkv webm mov avi gif; music: mp3 m4a flac wav ogg opus; pictures: jpg png webp bmp tiff ico pdf."
    if not can_make(src, to): return f"I can't turn a .{ext(src)} file into .{to}."
    args = dict(quality=quality or "normal", start=_secs(start), seconds=_secs(seconds), target_mb=_num(target_mb), codec=codec or "",
                max_size=int(_num(max_size)) if _num(max_size) else None)
    if can_make(src, to) == "image":
        try: dst, _ = convert_one(None, src, to, **args)
        except Exception as e: return f"That didn't work: {e}"
        return f"Done: {dst} ({_size(os.path.getsize(dst))})."
    try: ffmpeg()
    except ConvertError as e: return str(e)
    name = os.path.basename(src)
    def work(job):
        dst, how = convert_one(job, src, to, **args)
        job.message = f"{os.path.basename(dst)}, {_size(os.path.getsize(dst))} ({how})."; return dst
    job = jobs.submit(f"{name} → {to}", work)
    if jobs.wait(job, 20):                                                  # quick ones: answer now
        return f"Done: {job.result}. {job.message}" if job.status == "done" else f"That didn't work: {job.message}"
    return (f"Converting {name} to {to} in the background (job #{job.id}, {job.percent:.0f}% so far). "
            "I'll tell you when it's done; ask \"how's the conversion going?\" any time.")

def _folder_files(folder, to, only):
    d = resolve(folder)
    pat = (only or "*").lower()
    out = []
    for root, dirs, files in os.walk(d):
        dirs[:] = [x for x in dirs if not x.startswith(".") and not x.startswith("Converted (")]
        for n in sorted(files):
            p = os.path.join(root, n)
            if fnmatch.fnmatch(n.lower(), pat) and can_make(p, to) and ext(p) != to: out.append(p)
    return d, out

def _folder_preview(folder, to, quality="normal", only=""):
    to = to.lower().lstrip(".")
    try: d, files = _folder_files(folder, to, only)
    except NotAllowed as e: raise Skip(str(e))
    if not files: raise Skip(f"There's nothing in {folder} I can turn into {to}" + (f" matching {only}." if only else "."))
    total = sum(os.path.getsize(p) for p in files)
    return (f"Convert {len(files)} file{'s' * (len(files) != 1)} ({_size(total)}) to {to}?\n\nFrom: {d}\nInto: {os.path.join(d, f'Converted ({to})')}\n\n"
            + "\n".join("  " + os.path.relpath(p, d) for p in files[:10]) + (f"\n  … and {len(files) - 10} more" if len(files) > 10 else "")
            + "\n\nThe originals stay as they are. It runs in the background; I'll tell you when it's done.")

@tool("convert_folder", "Convert every video, song or picture in a folder (and its subfolders) to another type, e.g. all FLAC to mp3 "
      "or all HEIC photos to jpg. The new files go in a 'Converted (type)' folder; the originals stay.",
      {"type": "object", "properties": {"folder": {"type": "string", "description": "The folder"},
                                        "to": {"type": "string", "description": "The new type, e.g. mp3, jpg, mp4"},
                                        "quality": {"type": "string", "enum": ["normal", "best", "small"]},
                                        "only": {"type": "string", "description": "Optional name pattern, e.g. *.flac or *.heic"}},
       "required": ["folder", "to"]}, dangerous=True, explain=_folder_preview)
def convert_folder(folder, to, quality="normal", only=""):
    to = to.lower().lstrip(".")
    d, files = _folder_files(folder, to, only)
    target = os.path.join(d, f"Converted ({to})")
    def work(job):
        ok, bad = 0, []
        for i, p in enumerate(files):
            job.check()
            try:
                convert_one(job, p, to, quality or "normal", folder=os.path.join(target, os.path.relpath(os.path.dirname(p), d)), share=(i, len(files)))
                ok += 1
            except jobs.Cancelled: raise
            except Exception as e: bad.append(f"{os.path.basename(p)} ({e})")
        job.message = f"{ok} converted into {target}." + (f" {len(bad)} didn't work: " + "; ".join(bad[:5]) if bad else "")
        return target
    job = jobs.submit(f"{len(files)} files in {os.path.basename(d)} → {to}", work)
    return f"Started: converting {len(files)} files to {to} (job #{job.id}). I'll tell you when it's done."

@tool("media_info", "What's inside a video or music file: length, resolution, codecs, size.", {"path": "Full path of the file"})
def media_info(path):
    try: src = resolve(path)
    except NotAllowed as e: return str(e)
    if not os.path.isfile(src): return f"{src} isn't a file."
    if kind_of(src) == "image":
        from PIL import Image
        with Image.open(src) as im: return f"{os.path.basename(src)}: picture, {im.width}x{im.height}, {im.format}, {_size(os.path.getsize(src))}."
    try: i = probe(src)
    except ConvertError as e: return str(e)
    m, s = divmod(int(i["duration"]), 60); h, m = divmod(m, 60)
    parts = [f"{os.path.basename(src)}: {(f'{h}:{m:02d}:{s:02d}' if h else f'{m}:{s:02d}')} long, {_size(os.path.getsize(src))}"]
    if i["video"]: parts.append(f"video {i['video']} {i['width']}x{i['height']}" + (f" at {i['fps']:g} fps" if i["fps"] else ""))
    if i["audio"]: parts.append("sound " + ", ".join(i["audio"]))
    if i["subs"]: parts.append(f"{len(i['subs'])} subtitle track(s)")
    return ", ".join(parts) + "."

@tool("conversion_status", "How the background conversions are going (and the ones that finished recently).")
def conversion_status():
    js = [j for j in jobs.recent(8) if j.kind == "convert"]
    return "\n".join(j.describe() for j in js) if js else "No conversions yet."

@tool("cancel_conversion", "Stop a conversion that's running or waiting.", {"job": "The job number, e.g. 3 (or 'all')"})
def cancel_conversion(job):
    if str(job).lower().strip() == "all":
        n = [jobs.cancel(j.id) for j in jobs.recent(50) if j.status in ("waiting", "running")]
        return f"Stopped {len([x for x in n if x])} conversion(s)."
    j = jobs.cancel(str(job).strip("# "))
    return f"Stopped #{j.id} {j.title}." if j else f"There's no running conversion #{job}."
