"""eyes.py: Scarlett looks at pictures, your screen, and documents (her eyes are a picture-reading brain on this PC;
it downloads itself the first time. With the Claude brain, Claude looks instead)."""
import os
import attachments as A
from router import tool
from tools.safe_paths import resolve, NotAllowed

@tool("look_at_picture", "Look at a picture file and describe it or answer a question about it (who/what is in it, read text in it, "
      "what show or game it's from…).", {"path": "the picture (jpg, png, webp, heic…)", "question": "what to find out (optional)"})
def look_at_picture(path, question=""):
    try: f = resolve(path)
    except NotAllowed as e: return str(e)
    if not os.path.isfile(f): return f"I can't find {path}."
    if os.path.getsize(f) > 40 << 20: return "That picture is too big (over 40 MB)."
    return A.look(f, question)

@tool("look_at_screen", "Take a picture of the user's screen and look at it: what's open, an error message, what to click, a game…",
      {"question": "what to find out (optional)"})
def look_at_screen(question=""):
    try: path = A.screenshot()
    except Exception as e: return f"I couldn't take a picture of the screen ({e})."
    return f"(screenshot saved: {path})\n" + A.look(path, question or "Describe what's on this computer screen: the apps and windows, "
                                                                "any messages or errors (quote their text), and what the user seems to be doing.")

@tool("read_document", "Read a document's text (PDF, Word .docx, .txt, .md, .csv, subtitles…) to summarise it, answer questions or "
      "pull information out of it.", {"path": "the document"})
def read_document(path):
    try: f = resolve(path)
    except NotAllowed as e: return str(e)
    if not os.path.isfile(f): return f"I can't find {path}."
    if os.path.splitext(f)[1].lower() in A.IMAGES: return A.look(f, "Read all the text in this picture, exactly.")
    return A.read(f)
