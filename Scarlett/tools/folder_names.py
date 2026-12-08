"""
folder_names.py: rename the folders in a folder to just the name of each series or movie: Capital First Letters, spaces
instead of _ and dots, no years, no [tags] or (extra text), no 1080p / DVDrip / Complete Series. Only those folders'
names change: nothing inside them is touched. With look_up, the name is checked online (TVmaze, Wikidata) so it comes
out the way the show spells it ("Spongebob squarepants 1999 DVDRip" -> "SpongeBob SquarePants").
"""
import os, re, json, time, shutil, difflib
import logs
from router import tool, Skip
import router
from tools.safe_paths import resolve, NotAllowed
from tools import media as M, organize as O
from tools.name_tags import strip_release

log = logs.get(__name__)
JUNK = re.compile(r"\b(?:480p|576p|720p|1080p|2160p|4k|uhd|hdr|dvd(?:rip|r|5|9)?|bd(?:rip)?|blu[- ]?ray|brrip|web[- ]?(?:dl|rip)?|hdtv|"
                  r"x26[45]|h\.?26[45]|hevc|xvid|divx|aac(?:2\.0)?|ac3|dts|mp3|10bit|8bit|remux|proper|repack|extended|uncut|"
                  r"(?:the\s+)?complete(?:\s+(?:series|collection))?|full\s+series|box\s*set|boxset|seasons?\s*\d+(?:\s*[-–&]\s*\d+)?|"
                  r"s\d{1,2}(?:\s*[-–]\s*s?\d{1,2})?|all\s+seasons|eng(?:lish)?|dubbed|subbed|multi|dual\s+audio)\b", re.I)

def clean_name(raw):
    """'the_simpsons_(1989-2024)_[Complete.Series].1080p-GRP' -> 'The Simpsons'"""
    s = strip_release(raw)                                                  # 1080p, WEB-DL, x265, DTS-HD, -GROUP… (name_tags.py)
    s = re.sub(r"[\[{(].*?[\]})]", " ", s)                                  # anything in brackets
    s = re.sub(r"\s+M\d{2}\s*$", " ", s.strip())                             # "The Brave Little Toaster M01": movie 01
    s = re.sub(r"(?<=\w)[._](?=\w)|_", " ", s) if " " not in s.strip() else s.replace("_", " ")   # dots between words (S.H.I.E.L.D stays)
    s = re.sub(r"\b(?:19|20)\d{2}\s*[-–]\s*(?:(?:19|20)\d{2}|present)\b", " ", s)    # year ranges (a year in the title stays: Blade Runner 2049)
    s = JUNK.sub(" ", s)
    s = re.sub(r"\s+-\s*[A-Za-z0-9]+$", " ", s) if re.search(r"-[A-Z0-9]{2,}$", raw) else s   # a release group at the end
    s = re.sub(r"\s+", " ", s).strip(" -–.,&+")
    s = re.sub(r"^(?:of|and|&)\s+", "", s, flags=re.I)                     # "(The Complete Collection) Of Garfield"
    if not s: return raw.strip()
    return capitals(s)

SMALL = {"a", "an", "the", "and", "but", "or", "nor", "of", "in", "on", "at", "to", "for", "by", "from", "with", "as", "vs", "vs.", "via"}
LEADS_IN = SMALL | {"across", "into", "onto", "upon", "over", "under", "about", "after", "before", "through", "beyond", "behind",
                    "below", "above", "beneath", "around", "against", "among", "between", "inside", "outside", "without",
                    "within", "toward", "towards", "until", "like", "near", "off", "out", "up", "down", "past", "beside"}   # "Across the Spider-Verse"

def capitals(s):
    """Title Case the way film and TV databases write it: 'The Lord of the Rings', 'Tom and Jerry'.
    Small words (of, and, the…) stay small unless they start the name or follow ' - ' / ':'; a capital 'The' that
    starts a subtitle stays ('Mad Max 2 The Road Warrior'). Capitals already inside a word
    stay (SpongeBob, NCIS, DuckTales), and so do words like iCarly and eBay."""
    out, words = [], s.split(" ")
    for n, w in enumerate(words):
        i = next((k for k, c in enumerate(w) if c.isalpha()), None)                # "(500)" or "'Allo": the first letter
        starts = n == 0 or n == len(words) - 1 or words[n - 1] in ("-", "–", "—") or words[n - 1].endswith((":", "-"))
        if i is None or (w[i].islower() and any(c.isupper() for c in w[i + 1:])): out.append(w)
        elif w.lower() in SMALL and not starts and i == 0 and \
                (w.lower() not in ("the", "a", "an") or out[-1].lower() in LEADS_IN):
            out.append(w.lower())                     # a capital The/A after a name starts a subtitle: "Star Trek II The Wrath of Khan"
        else: out.append(w[:i] + w[i].upper() + w[i + 1:])
    return M.clean(" ".join(out))

def _online(name):
    """the show's own spelling of the name, if it's clearly the same show (or a film's)"""
    try:
        s = M.show_info(name)
        cand = s["name"] if s else None
        if not cand:
            from tools import lookup as L
            f = L.series(name) or L.film(name)
            cand = f and f.get("name")
        if cand and difflib.SequenceMatcher(None, re.sub(r"\W", "", cand.lower()), re.sub(r"\W", "", name.lower())).ratio() >= 0.85:
            return capitals(cand)
    except Exception as e: log.info("online name for %s: %s", name, e)
    return None

def _yes(v): return v if isinstance(v, bool) else str(v).strip().lower() not in ("false", "no", "0", "off", "")

def plan(folder, look_up=True):
    """[(old full path, new name, note)] for the folders inside `folder` whose names would change"""
    look_up = _yes(look_up); root = resolve(folder)
    if not os.path.isdir(root): raise Skip(f"{folder} isn't a folder.")
    out, taken = [], {e.name.lower() for e in os.scandir(root) if e.is_dir()}
    for e in sorted(os.scandir(root), key=lambda e: e.name.lower()):
        if not e.is_dir() or e.name.startswith(".") or e.name == O.TO_DELETE: continue
        new = clean_name(e.name)
        if look_up: new = _online(new) or new
        try:                                                              # a movie's folder: its year only when two share the name
            seasons = any(x.is_dir() and re.match(r"(?i)(?:.*\s)?seasons?\s*\d", x.name) for x in os.scandir(e.path))
        except OSError: seasons = True
        if not seasons:
            from tools import movie_files as MF, retro_tv as RT
            new = RT.movie_name(new, MF.year_in(e.name))
        if new == e.name: continue
        note = ""
        if new.lower() in taken and new.lower() != e.name.lower(): note = "a folder with that name is already there: skipped"
        else: taken.add(new.lower())
        out.append((e.path, new, note))
    return out

_plans = {}

def _preview(folder, look_up=True):
    p = plan(folder, look_up); _plans[os.path.normcase(resolve(folder))] = p
    rows = [{"src": o, "dst": os.path.join(os.path.dirname(o), n), "why": note, "skip": bool(note)} for o, n, note in p]
    def put_back(kept):
        p[:] = [(r["src"], os.path.basename(r["dst"]), "") for r in kept]
    router.review_rows(rows, put_back, root=resolve(folder)).extract_ok = False     # (only names change here)
    todo = [x for x in p if not x[2]]
    if not todo: raise Skip("All the folder names there are already clean." + (f" ({len(p)} would clash with a folder already there.)" if p else ""))
    lines = [f"{os.path.basename(o)}  ->  {n}" + (f"   ({note})" if note else "") for o, n, note in p]
    return f"Rename {len(todo)} folder{'s' * (len(todo) != 1)} in {resolve(folder)}? (Only the names change.)\n\n" + "\n".join(lines)

def run(p, root):
    done, moves = [], []
    for old, new, note in p:
        if note: continue
        dst = os.path.join(os.path.dirname(old), new)
        try:
            if old.lower() == dst.lower():                                      # only the capitals change (Windows needs two steps)
                tmp = old + ".renaming"; os.rename(old, tmp); os.rename(tmp, dst)
            else: os.rename(old, dst)
            moves.append([old, dst]); done.append(new)
        except OSError as e: log.warning("rename %s: %s", old, e)
    if moves:
        os.makedirs(os.path.dirname(O._log_path()), exist_ok=True)
        with open(O._log_path(), "a", encoding="utf-8") as f:
            f.write(json.dumps({"batch": time.strftime("%Y%m%d-%H%M%S"), "at": time.strftime("%Y-%m-%d %H:%M:%S"),
                                "title": "Clean folder names", "root": root, "moves": moves, "removed_dirs": []}) + "\n")
    skipped = [n for _, n, note in p if note]
    return (f"Renamed {len(done)} folder{'s' * (len(done) != 1)}." + (f" Skipped {len(skipped)} (a folder with that name was already there)." if skipped else "")
            + " Say \"undo\" to put the old names back.")

@tool("clean_folder_names", "Rename the folders inside a folder to just the series or movie name: Capital First Letters, spaces instead "
      "of _ or dots, no years, no [tags] or extra text like 1080p, DVDrip or Complete Series. Only those folders' names change, "
      "nothing inside them. Shows the new names and waits for the user's OK.",
      {"folder": "the folder whose subfolders to rename, e.g. F:\\Videos\\Family Series\\Cartoons",
       "look_up": "true to check each name online so it's spelled the show's way (default true)"}, dangerous=True, explain=_preview)
def clean_folder_names(folder, look_up=True):
    root = resolve(folder)
    p = _plans.pop(os.path.normcase(root), None) or plan(folder, look_up)
    return run(p, root)
