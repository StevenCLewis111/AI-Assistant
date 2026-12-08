"""
app_info.py: which program this copy is. Scarlett and the Retro TV Emulator Organizer share one GitHub repo
(StevenCLewis111/AI-Assistant), each in its own folder, with its own version numbers and its own releases.

    NAME        what the program is called (window title, zip name, messages)
    REPO_DIR    its folder in the repo
    TAG         its release tags: TAG + version, e.g. scarlett-v0.12.38
    ZIP         its download: ZIP-<version>.zip
    PORT        the local port the running copy listens on (so the two can run side by side)
"""
NAME = "Scarlett"
REPO_DIR = "Scarlett"
TAG = "scarlett-v"
ZIP = "Scarlett"
PORT = 47821
APP_ID = "StevenCLewis.Scarlett"
OLD_TAGS = True                     # the plain v0.x.y tags from before the split are Scarlett's too

# both programs in the repo: tag prefix -> (folder, zip name). The release workflow builds whichever was tagged.
ALL = {"scarlett-v": ("Scarlett", "Scarlett"),
       "organizer-v": ("Retro TV Emulator Organizer", "Retro TV Emulator Organizer")}
