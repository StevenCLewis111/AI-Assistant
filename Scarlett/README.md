# Scarlett: a personal assistant for your PC

Your own desktop AI assistant: chat with it, have it open apps and websites, look through your folders, read files,
check on the PC and run your own scripts. Its brain runs **on your computer** (Ollama, on the Arc A380), or in the cloud if
you choose. It's its own app: other apps, Instant Easel included, are just things it can open for you.

It also comes with a **phone app** for your Samsung: talk to her and have her do things on the PC from anywhere.

**Get her:** download the newest `Scarlett-x.y.z.zip` from the [Releases page](https://github.com/StevenCLewis111/AI-Assistant/releases/latest). After that she updates herself, from GitHub or from a newer `Scarlett-x.y.z.zip` you've downloaded ("update from the zip").

This is **version 0.7 = Stages 1–3 + the phone app + tidying files, your movie/TV library, her full-body avatar, publishing to GitHub and converting files** (see [CHANGELOG.md](CHANGELOG.md)) of the build plan: the foundations, the brain and the chat window.
Voice, memory and the avatar come next. To rename her, change `assistant_name` in `config/settings.json`.

## What it does today

- Chat in its own window (or a terminal), with answers appearing as they're written.
- Skills: open apps, websites, folders and files; list and find files; read text files; the time; how the PC is doing;
  run your scripts from `scripts/`. Anything that runs things **asks you first**.
- Pages: Chat, Settings (brain, model, your name, always-on-top), Downloads, Phone, Theme (rainbow colour sliders) and Log.
  Everything else, you just ask her in the chat.
- Tray icon and a Ctrl+Alt+Space show/hide hotkey (after setup installs the add-ons).
- Every conversation is saved in `logs/history.db`.

## Set it up (once)

1. Install **Python 3.12** from python.org. On the first installer page tick **Add python.exe to PATH**.
2. Install **Ollama** from ollama.com (Windows download). It runs the brain on your Arc graphics card.
3. Put this folder somewhere handy, e.g. `C:\Scarlett`, and double-click **setup.bat**.
4. Double-click **run.bat**. The first start downloads the brain (`llama3.2:3b`, about 2 GB); the status line shows progress.

## Use it

- **run.bat**: the window. Closing it hides it to the tray; Ctrl+Alt+Space brings it back. Quit from the tray menu.
- **run.bat cli**: the terminal version. **run.bat debug**: logs everything (full prompts, skill calls, timings).
- Type `/help` for commands: `/clear`, `/skills`, `/model qwen3:8b`, `/engine anthropic`, `/debug on`, `/log`, `/quit`.

Try: "How's my PC doing?", "What's new in my downloads?", "Open Spotify", "Run my hello script".

## Converting files

Ask in plain words, on the PC or the phone:

- "Convert Holiday.mkv to mp4" · "Get the audio out of this video" · "Make this video 25 MB so I can send it"
- "Make a 5-second gif from 1:20 in this video" · "Convert my FLAC folder to mp3" · "Turn these HEIC photos into jpg"
- "Make this picture 1920 wide" · "What's in this file?" · "How are my conversions going?" · "Stop the conversion"

The new file goes next to the original (folders go into a `Converted (type)` folder); the original is never changed or
overwritten. Changing only the container (mkv → mp4) copies the streams: seconds, no quality lost. Video encoding uses
your **Intel Arc graphics card** (Quick Sync: H.264, HEVC and AV1) when it can, and the processor otherwise. Video and
music run in the background, one at a time, and she tells you when each is done (on the phone too).
Turn the graphics card off with `convert.use_gpu: false` in config/settings.json.

## Animated Scarlett

Scarlett has a whole body: an original animated character (drawn live, no video) on the phone and beside the chat on the PC.
Show her **close-up**, **full body**, or **auto** (zooms in while she talks or listens, full body otherwise), and she gestures:
waves hello, hand on chin to think, types on a glowing screen while working, talks with her hands, cheers, shrugs.
She breathes, blinks and looks around; leans in and nods when listening (headset light green), looks up with thinking
dots while she works (yellow), moves her lips as she talks (blue), smiles when a job's done, looks worried if it fails,
and raises her brows when she asks **Allow this?**. Tap her and she'll bounce.

- **Phone:** the **◉** button switches to **face mode**: Scarlett fills the screen and her words appear as captions,
  ideal with *Conversation mode* for talking hands-free. **Settings** can hide her.
- **PC:** Settings > **Show Scarlett** turns her on or off.

### Create-a-Scarlett (change everything about her)

Phone: ⚙ > **Change her look**. PC: Settings > **Change her look…** (a page of the window; ‹ Back returns to Settings). Or just ask: *"change your
hair to a blonde bob"*, *"put your glasses on"*.

- **Body:** height, build, shoulders, waist, hips, head size, skin colour.
- **Face / Eyes:** face width, jaw, chin, nose, mouth, lips, freckles; eye size, spacing, height, tilt, iris; brows.
- **Hair:** long, wavy, bob, pixie, ponytail, braid, bun; swept, straight or curtain bangs, or a middle part; length; colour.
- **Makeup:** lipstick, blush, lashes / liner, eyeshadow.
- **Outfit:** jacket, T-shirt, tank, blouse, sweater, hoodie or dress; plain, stripes, dots, flowers, plaid; pants, jeans,
  skirt or shorts; tights; sneakers, boots or flats; belt.
- **Extras:** glasses, earrings, necklace, hat, and the headset (headset + mic, headphones or earbuds; off by default).

Every colour has quick picks plus "any colour". **Start from** has ready-made looks and the ones you save.
**Random** surprises you, **Undo** steps back. Her look is saved on the PC, so the phone and the PC window match.

### Realistic 3D Scarlett

1. On a computer, open **MetaPerson Creator** (avatarsdk.com, first avatar free) or **Avaturn** (avaturn.me), with
   the permission of the person whose photo you use.
2. Upload one sharp, straight-on photo: neutral face, even light, **glasses off** (add glasses in their editor afterwards).
3. Choose hair and outfit there, and **export the full body as GLB**.
4. On the PC: Settings > Change her look… > **3D model** > **Choose her .glb file…** (on the phone: Realistic 3D). Or download it to your PC and say
   *"use my 3D model"* (she takes the newest .glb from Downloads).

On the phone she blinks, looks around, lip-syncs and gestures with the model's own face shapes and skeleton, and the
camera zooms in to talk. The PC window keeps the cartoon; the creator page shows her in 3D on the PC.
Say *"switch to your cartoon look"* to go back. The model is kept in `config/avatar/`: it's never uploaded to
GitHub and updates never touch it.

## Tidy media (shows, movies, music)

Just ask her in the chat: *"tidy F:\Videos"*. Nothing changes until you say yes to the plan she shows you.

- She looks up every video and song online (TVmaze, Wikidata, MusicBrainz; TMDB too with a key), renames them to short clean
  names and sorts TV into Show > Season folders and everything into genre folders.
- She only sorts and renames unless you ask for more: *"…and convert the videos to mp4"*, *"…and convert the music to mp3"*,
  *"…and send the originals to the Recycle Bin"*, *"…without genre folders"*, *"…keep the 1080p in the names"*,
  *"…put the library in F:\Library"*.
- To check names without changing anything: *"which shows in F:\Videos\Cartoons don't follow Show\Show Season 1\Show S01E01?"*

| What | Where it goes |
|---|---|
| `Pokemon.S01E01.DVDRip.XviD.avi` | `TV Shows\Anime\Pokémon\Season 01\Pokémon - S01E01 - Pokémon - I Choose You!.mp4` |
| `Pokemon S01M01.avi` | `TV Shows\Anime\Pokémon\Season 01\Pokémon - S01M01.mp4` (after that season's episodes) |
| `The.Matrix.1999.1080p.BluRay.x264.mkv` | `Movies\Sci-Fi\The Matrix (1999)\The Matrix (1999).mp4` |
| `01 - daft punk - one more time (Official Video).flac` | `Music\Electronic\Daft Punk\Daft Punk - One More Time.mp3` |

The report lists missing episodes and whole missing seasons, a show's movies, the other movies in a series you've started,
and anything not recognised (home videos stay where they are). *"Undo that"* puts files back; converted originals are in the Recycle Bin.

## Downloads (add-ons)

The **Downloads** tab has everything that doesn't come with Scarlett, each with its own button, plus **Download all**.
Downloads run in the background one at a time while you keep chatting; Windows may ask you to allow Ollama, Git and Tailscale.

| Group | What you get |
|---|---|
| Essentials | tray icon, Ctrl+Alt+Space hotkey, her animated picture, phone QR code, movie & TV name reader, converter (FFmpeg) |
| Brain | Ollama (runs her brain on your PC), Llama 3.2 (quick), Qwen 3 (smarter), Gemma 3 and Moondream (she can look at pictures) |
| Voice | her voice on the PC (Settings > Her voice), voices Amy, Jenny and HFC, and a 🎤 button to talk to her on the PC |
| Fun skills | weather, jokes & facts, trivia quiz, Wikipedia & dictionary, NASA picture of the day, currency, dice & coins |
| Apps | Git (publishing to GitHub), Tailscale (the phone app away from home) |

You can also ask her: *"what add-ons can I get?"*, *"download the weather skill"*, *"download all the add-ons"*.
Fun skills use free web services (Open-Meteo, Wikipedia, NASA, Open Trivia DB and others) and need no account.
Weather comes in °F; set `"units": "metric"` in the settings file for °C.

## Tidying your folders

Ask in plain words, on the PC or the phone:

- "Tidy my Downloads" (by type: PDFs, Pictures, Installers, Archives …) · "Sort my Pictures by date" (Year\Month)
- "Sort my movies and shows by genre" · "Find duplicates in Documents" · "Move the duplicates to To delete"
- "Invoices always go to Documents\Finances" (a rule she remembers) · "Apply my rules to Downloads"
- "Rename IMG_4821.jpg to Beach day" · "Move the report to Desktop" · **"Undo that"**

**How she keeps it safe:** she makes a plan first and shows it in the **Allow this?** box (every destination folder,
how many files, examples). Nothing moves until you press **Yes**. Every move is logged (`logs/moves.jsonl`), so "undo that"
puts it all back. She **never deletes**: junk, samples and duplicates go into a `To delete` folder for you to check and
empty yourself. She never overwrites (a taken name gets " (2)"), skips files still downloading, and only touches the
folders listed in **Settings > Folders she can use** (Documents, Downloads, Desktop, Pictures, Videos and Music to start;
press **Add folder…** for your movie drive).

## Your movie and TV library

She reads each video's file name, looks the title up online and sorts it Plex/Jellyfin style:

```
Movies\Sci-Fi\Arrival (2016)\Arrival (2016) [720p].mkv
TV Shows\Sci-Fi\The Expanse\Season 02\The Expanse - S02E05 - Home [1080p].mkv
```

Subtitles move with their video; samples and leftover .nfo/.txt files go to `To delete`; home videos and anything she
doesn't recognise stay put. Each title gets one genre folder, the most specific of its genres (Sci-Fi beats Drama).
To keep the library somewhere else, set **Settings > Media library** (e.g. `D:\Media`).

**"Check my movies and shows"** writes a **library report** (opens on the PC, saved in Documents\Scarlett Reports) and
reads you the highlights:
missing episodes per show (aired so far, by season, "whole season" when one's missing entirely), episodes that aired in
the last 30 days, what's coming up and when, complete shows, **movie series you're part-way through** ("you have 1 of 2
in the Dune Collection, missing Dune (2021)"), duplicate copies with their quality and size, files below 720p worth
upgrading, totals by genre, your biggest files, and anything she couldn't recognise.
Also: "Is Severance still running?", "What's this file?"

**Lookups:** TV shows come from **TVmaze** (free, no key). Movie genres and collections come from **TMDB**: get a free key
at themoviedb.org (Settings > API) and paste it into **Settings > Movie lookup key**. Without a key she guesses movie
genres with her own brain (and tells you they're guesses) and leaves out collections. Lookups are remembered in
`logs/media_cache.json`, so a second run is quick (TV is refreshed weekly for new episodes).

## Updates

Once a day Scarlett checks GitHub for a new release and tells you what's new (on the PC, and on the phone next time you
open it). To update, press **Settings > Updates > Update now**, or just say **"update yourself"** (from the phone too).
She shows the release notes in **Allow this?**, then:

1. downloads the release and checks it really is Scarlett,
2. backs up every file it will change (`backups/`, the last 3 kept),
3. puts the new files in place, keeping **your settings, keys, history, theme and your own scripts**. If you've edited
   one of her files yourself (like `config/persona.md`), your version stays and the new one is saved beside it as `.new`,
4. installs any new add-ons,
5. **tests the new version**, and if anything fails to load she **puts the old version back by herself**,
6. restarts.

Changed your mind? **"Go back to the last version"** or **Settings > Undo last update**. Say `/version` to see which
version you have. Turn the daily check off with the toggle next to the buttons.

## Publishing to GitHub (for Steve)

Double-click **publish.bat** (or tell Scarlett **"publish yourself to GitHub"**). She uses Git and the GitHub sign-in on
this PC (a GitHub window pops up the first time; or put `GITHUB_TOKEN=...` in `config/.env`). She keeps a copy of the
repo in `C:\Users\<you>\AI-Assistant`, puts her files at the top of it (never your settings, keys, history or logs),
commits "Scarlett <version>", tags it and pushes. GitHub then runs the tests and builds the release download.
"Check GitHub" tells you when it's done. Needs Git for Windows (git-scm.com).

## Making a new version (for Steve)

1. Make the changes, run the tests: `.venv\Scripts\python -m pytest`
2. Put the new number in `VERSION` (e.g. `0.4.0`) and add a `## 0.4.0 (date)` section to `CHANGELOG.md`. Those lines
   are the notes Scarlett shows before updating.
3. Double-click **publish.bat** (or say "publish yourself to GitHub"). By hand instead: commit, `git tag v0.4.0`, `git push origin main v0.4.0`
4. GitHub Actions tests it on Windows and Linux, builds `Scarlett-0.4.0.zip` and publishes the release. Every copy of
   Scarlett sees it at her next daily check.

## The phone app

Scarlett serves her own phone app. You install it from Chrome on the phone (no app store), and it looks like her PC window:
chat, a mic button, spoken replies, quick buttons (How's my PC?, Play/pause, Volume, Lock PC) and the same
"Allow this?" question before anything risky, answered on the phone.

**Connect (once, about 10 minutes):**

1. Install **Tailscale** on the PC and the phone (tailscale.com/download; Play Store on the phone), and sign in
   to the **same account** on both. It's free for personal use and makes a private, encrypted link between your
   own devices, at home or away. No router changes.
2. In Scarlett on the PC: **Phone** tab > **Set up Tailscale address**. (The first time, Tailscale may show a link
   asking you to turn on HTTPS for your account: open it, press Enable, then press the button again.)
3. Turn **Phone access** on. A QR code appears.
4. On the phone, scan the QR code with the camera and open the link in **Chrome**. Then Chrome menu (⋮) >
   **Add to Home screen** > **Install**. Scarlett is now an app icon on your phone.
5. Tap the mic and allow the microphone the first time.

**Home Wi-Fi instead of Tailscale:** choose *Home Wi-Fi* on the Phone tab and scan the code. It works only on your
home network, and the app's mic button can't work there (Chrome only allows the mic on secure https addresses),
so talk with your keyboard's own mic key instead. Windows may ask to allow Python through the firewall: allow it on
**Private networks** only.

**Safety:** the QR code carries a secret pairing key; without it the PC answers nothing. Wrong keys are locked out
after 10 tries. **New pairing code** on the Phone tab disconnects every phone paired before. Shutdown, restart,
sleep and running scripts always ask "Allow this?" first.

**PC skills for the phone:** lock the PC, play/pause/next/previous, volume up/down/mute, sleep, restart and shut
down (60-second countdown; "cancel the shutdown" stops it), plus everything else she can do.

**Leave her running:** `run.bat` keeps her in the tray. For phone access without the window, run
`.venv\Scripts\pythonw.exe main.py --serve` (or add that to Task Scheduler at log-on).

## Choosing a brain

| Brain | Speed on your PC | Notes |
| --- | --- | --- |
| `llama3.2:3b` (default) | fast | ~2 GB; good for everyday commands |
| `qwen3:4b` | fast | a little smarter; good with skills |
| `qwen3:8b` | slow (~5 words/s) | smarter; fills most of the A380's 6 GB |
| Claude / OpenAI | fast | cloud, paid per use: Settings > Brain, key in `config/.env` |

Pick one in Settings > Model; a new local model downloads the first time it's used. Only one local model fits on the
graphics card at a time, so heavy GPU apps (games, image AI) running alongside will slow it down.

## Folders

```
main.py            start here (--cli, --check, --debug)
config/            settings.json (made on first run), persona.md (its personality and rules), .env (API keys)
core/              config, logs, brain (talks to the model), local_ai (Ollama: start, download models),
                   router (skills), assistant (one conversation turn), history, commands, cli
tools/             one file per group of skills: add a file with @tool functions to teach it more
                   (organize.py: tidying + undo; media.py: movie/TV lookups, genre sorting, library report)
scripts/           your own automations (.py .bat .ps1) the assistant can run, after asking
core/phone_server.py  the phone link: serves the phone app, pairing key, streamed answers
phone/             the phone app (index.html, app.js, avatar.js, style.css, manifest, icons)
ui/                theme.py (the look), chat_window.py, avatar.py + avatar_model.py (animated Scarlett), extras.py, fonts/
tests/             pytest: run  .venv\Scripts\python -m pytest
logs/              assistant.log, history.db
```

## Teaching it a new skill

```python
# tools/greetings.py
from router import tool

@tool("say_hi", "Say hi to someone by name.", {"name": "Who to greet"})
def say_hi(name):
    return f"Hi {name}!"                    # the text the brain reads back
```

Add `dangerous=True` to make it ask first. Restart the assistant and she can use it (ask her "what can you do?").

## If something goes wrong

- **"The brain didn't start"**: Settings > Test the brain says why (usually: Ollama not installed, or not running; open
  the Ollama app from the Start menu).
- **Slow answers**: update the Arc driver; use `llama3.2:3b`; close other GPU-heavy apps.
- **Phone says "can't reach your PC"**: is Scarlett running with Phone access on? Is Tailscale connected on both?
  Open the address under the QR code in the phone's Chrome to check.
- **Mic button does nothing**: you're on the Home Wi-Fi address; use the Tailscale one, or your keyboard's mic.
- **Anything else**: Log page, or `run.bat debug`, then send me `logs/assistant.log`.

Fonts: Courier Prime, SIL Open Font License (`ui/fonts/CourierPrime-OFL.txt`).
