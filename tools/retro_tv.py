"""
retro_tv.py: what Steve's Retro TV Emulator (github.com/StevenCLewis111/RetroTVEmulator) expects from the media she
organizes. Her naming, folders and converting follow this, and her instructions include GUIDE.

How the emulator reads a library (from its README and scripts/media/media.py):
  - TV:  TV Shows\\<Show>\\Season 1\\<Show> S01E01.mkv. "Season 1", "Season 01" and "<Show> Season 1" folders all work, and
         S01E01 or "Season 1 Episode 1" in the name. Folders like Cartoons, Comedy, Anime above the shows are fine (they
         are never taken for a show's name).
         A show's movies: S04M02 (season 4's 2nd movie, after its episodes), S01E11M01 (plays after S01E11), M01 (after
         the whole series).
  - Movies: anything under a folder named Movies is a movie. A folder whose name has "Movie"/"Movies" in it is a
         collection (Iron Man Movies): it plays in random order unless the channel is on Marathon. Files in it can be
         numbered "1. Name" / "01. Name" (the number is dropped in the guide). A film in parts needs "Part 1" / "Part 2".
  - It rejects two files with the same name and different types (Show S01E01.avi beside Show S01E01.mp4), and skips
         files tagged sample, trailer, featurette, extras, bonus or unaired.
  - Captions: beside the video with the same name (Show S01E01.srt, Show S01E01.en.srt); SRT VTT ASS SSA SUB SMI.
  - Video it plays: MP4 MKV AVI MOV WEBM M4V WMV FLV MPG MPEG TS M2TS. Music: MP3 WAV OGG FLAC M4A AAC WMA.
  - Commercials and bumpers: clips of 5 minutes or less (anything longer is rejected as a commercial).
  - The guide drops years, release tags and episode markers from what it shows, but clean names work best.
"""
import os, re

NAME = "Retro TV Emulator"
VIDEO_OK = {".mp4", ".mkv", ".avi", ".mov", ".webm", ".m4v", ".wmv", ".flv", ".mpg", ".mpeg", ".ts", ".m2ts"}
MUSIC_OK = {".mp3", ".wav", ".ogg", ".flac", ".m4a", ".aac", ".wma"}
CAPTIONS_OK = {".srt", ".vtt", ".ass", ".ssa", ".sub", ".smi"}
COMMERCIAL_MAX_SECONDS = 5 * 60
SKIPPED_WORDS = re.compile(r"(?i)(?:^|[ ._()\[\]-])(?:unaired[ ._-]*pilot|unaired|bonus|extras?|featurette|trailer|sample)(?:$|[ ._()\[\]-])")

def plays_video(path): return os.path.splitext(path)[1].lower() in VIDEO_OK
def plays_music(path): return os.path.splitext(path)[1].lower() in MUSIC_OK

def needs_converting(path):
    """only what the emulator can't play (.vob .divx .ogm .rmvb .3gp, .opus .ape .aiff .alac .wv .mka…): everything else stays as it is"""
    e = os.path.splitext(path)[1].lower()
    from tools import media as M
    if e in M.VIDEO or e in {".vob", ".divx", ".ogm", ".rmvb", ".rm", ".3gp", ".asf", ".f4v", ".mts", ".dv"}: return e not in VIDEO_OK
    if e in {".mp3", ".flac", ".m4a", ".wav", ".ogg", ".opus", ".wma", ".aac", ".aiff", ".aif", ".ape", ".alac", ".wv", ".mka"}:
        return e not in MUSIC_OK
    return False

def season_folder(show, season):
    """'The Simpsons Season 1' (inside a folder named 'The Simpsons')"""
    return f"{show} Season {int(season)}"

def episode_name(show, season, episodes, title=""):
    """'The Simpsons S01E02 - Bart the Genius' (two-parters: S01E01E02)"""
    eps = "".join(f"E{int(e):02d}" for e in (episodes if isinstance(episodes, (list, tuple)) else [episodes]))
    return f"{show} S{int(season):02d}{eps}" + (f" - {title}" if title else "")

def season_movie_name(show, season, number, after_episode=None, title=""):
    """a show's movie: 'Pokemon S01M01 - Mewtwo Strikes Back', or S01E11M01 to play after episode 11, or M01 after the series"""
    tag = (f"S{int(season):02d}E{int(after_episode):02d}M{int(number):02d}" if season and after_episode else
           f"S{int(season):02d}M{int(number):02d}" if season else f"M{int(number):02d}")
    return f"{show} {tag}" + (f" - {title}" if title else "")

def numbered(n, name):
    """a movie in a collection, in release order: '01. Iron Man (2008)'"""
    return f"{int(n):02d}. {name}"

def caption_name(video_path, lang=""):
    """the caption file's name for a video: same name, optional language: 'Show S01E01.en.srt'"""
    stem = os.path.splitext(os.path.basename(video_path))[0]
    return stem + (f".{lang}" if lang else "")

def clashes(paths):
    """files the emulator would reject: same name, different type, in one folder -> [[path, path], …]"""
    seen = {}
    for p in paths:
        seen.setdefault((os.path.normcase(os.path.dirname(p)), os.path.splitext(os.path.basename(p))[0].lower()), []).append(p)
    return [v for v in seen.values() if len(v) > 1]

GUIDE = (
    "Everything you organize is for {user}'s Retro TV Emulator, which turns the library into TV channels. It expects:\n"
    "- TV: TV Shows\\<Show>\\<Show> Season 1\\<Show> S01E01 - <Episode title>.mkv (\"Season 1\" folders work too; genre "
    "folders such as Comedy above the shows are fine). A show's movies are tagged S04M02 (season 4's 2nd movie), "
    "S01E11M01 (plays after episode 11) or M01 (after the whole series).\n"
    "- Movies: under a Movies folder. A series goes together in '<Series> Movies' with each film numbered in release order: "
    "'01. Iron Man (2008)', '02. Iron Man 2 (2010)'. A film in parts needs 'Part 1' / 'Part 2'.\n"
    "- Music: Music\\<Artist>\\<Album>\\01 - <Song>.mp3, with proper artist, album and song names.\n"
    "- Captions sit beside the video with the same name (Show S01E01.srt or .en.srt).\n"
    "- It plays MP4 MKV AVI MOV WEBM M4V WMV FLV MPG MPEG TS M2TS and MP3 WAV OGG FLAC M4A AAC WMA: only convert other "
    "types. Never leave two files with the same name and different types in one folder: the emulator rejects them.\n"
    "- Files named sample, trailer, featurette, extras, bonus or unaired are skipped by it. Commercials and bumpers are "
    "clips of 5 minutes or less.")
