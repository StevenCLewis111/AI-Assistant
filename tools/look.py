"""look.py: "change your hair to a blonde bob", "put your glasses on", "open the character creator"."""
import json, webbrowser

OPENERS = []                     # the PC window adds itself here, so the creator opens as a page of the window
import config as C
from router import tool

STYLES = ("hairStyle long|wavy|bob|pixie|ponytail|braid|bun; bangs swept|straight|curtain|part; "
          "top jacket|tee|tank|blouse|sweater|hoodie|dress; pattern plain|stripes|dots|floral|plaid; bottom pants|jeans|skirt|shorts; "
          "legwear bare|tights; shoes sneakers|boots|flats; belt on|off; glasses none|cateye|round|oval|square; "
          "earrings none|studs|hoops|drops; necklace none|chain|pendant|choker; hat none|beanie|cap|bow|headband; headset none|mic|headphones|earbuds")
COLOURS = "skin eyes hair lips shadow outfit accent bottomColour tightsColour shoesColour frames jewel hatColour headsetColour (#rrggbb)"
SLIDERS = ("-1 to 1: height build shoulders waist hips headSize faceWidth jaw chin noseSize noseLength mouthWidth lipFull eyeSize "
           "eyeSpacing eyeHeight eyeTilt irisSize browHeight browThick browArch hairLength frameThick; 0 to 1: freckles blush lashes shadowAmount")

@tool("change_my_look",
      "Change how Scarlett's animated character looks. changes is a JSON object of only what to change. Styles: " + STYLES +
      ". Colours: " + COLOURS + ". Sliders: " + SLIDERS + ". reset=true goes back to the default look first.",
      {"type": "object", "properties": {
          "changes": {"type": "object", "description": "e.g. {\"hairStyle\": \"bob\", \"hair\": \"#d9a441\", \"glasses\": \"round\"}"},
          "reset": {"type": "boolean"}}, "required": ["changes"]})
def change_my_look(changes=None, reset=False):
    import phone_server
    if isinstance(changes, str):
        try: changes = json.loads(changes)
        except ValueError: changes = {}
    new = phone_server.clean_look(changes or {})
    if not new and not reset: return "I didn't find anything I know how to change. Try a hairstyle, an outfit, a colour or glasses."
    look = {} if reset else dict(C.get("avatar.look") or {})
    look.update(new); C.set("avatar.look", look)
    return "Done, I've changed: " + (", ".join(f"{k} → {v}" for k, v in new.items()) or "back to my usual look") + "."

@tool("open_character_creator", "Open Change her look (every hairstyle, outfit, face and body option) in Scarlett's window on the PC.")
def open_character_creator():
    if OPENERS:
        for fn in OPENERS: fn()
        return "I've opened Change her look in my window. Everything you change is saved straight away."
    import phone_server
    webbrowser.open(phone_server.creator_link())
    return "I've opened the character creator in your browser. Everything you change is saved straight away."

@tool("use_3d_model",
      "Make the realistic 3D model (a .glb file from MetaPerson Creator, Avaturn or similar) Scarlett's look on the phone. "
      "path is the .glb file; leave it empty to use the newest .glb in the folders Scarlett may use (Downloads, Desktop…).",
      {"path": "the .glb file, or empty"})
def use_3d_model(path=""):
    import os, glob, phone_server
    from tools.safe_paths import resolve, NotAllowed
    if path:
        try: f = resolve(path)
        except NotAllowed as e: return str(e)
    else:
        found = []
        for d in C.allowed_folders(): found += glob.glob(os.path.join(d, "*.glb"))
        if not found: return "I couldn't find a .glb file in Downloads, Desktop or your other folders. Export her from MetaPerson as GLB first."
        f = max(found, key=os.path.getmtime)
    if not os.path.isfile(f) or not f.lower().endswith(".glb"): return f"{f} isn't a .glb file."
    if os.path.getsize(f) > phone_server.MODEL_MAX: return "That model is too big (over 120 MB)."
    with open(f, "rb") as fh: data = fh.read()
    try: phone_server.save_model(data)
    except ValueError as e: return str(e)
    return f"Done: I'm using {os.path.basename(f)} as my 3D look. Open the phone app to see me (the PC window keeps the cartoon)."

@tool("set_avatar_mode", "Switch Scarlett between her cartoon look and her realistic 3D model on the phone.",
      {"mode": "cartoon or 3d"})
def set_avatar_mode(mode="cartoon"):
    import phone_server
    mode = "3d" if "3" in str(mode).lower() or "real" in str(mode).lower() else "cartoon"
    if mode == "3d" and not phone_server.model_info(): return "I don't have a 3D model yet. Say \"use my 3D model\" after you've downloaded the .glb."
    C.set("avatar.mode", mode); return f"Switched to my {'realistic 3D' if mode == '3d' else 'cartoon'} look."
