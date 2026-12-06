# Changelog

Each version's notes are what Scarlett shows you before she updates herself.

## 0.12.8 (2026-12-06)

- **New: check names without changing anything.** "Look in F:\Videos\Series\Cartoons\Family and tell me which ones don't
  follow Show\Show Season 1\Show S01E01" lists, show by show, what doesn't match: season folders and episodes named
  differently (with an example of what they should be), episodes not in a season folder, files with no episode number she
  can read, and show folder names that could be cleaner. Nothing is renamed; ask her to fix them afterwards.
- **No more "Sorry, I got tangled up" when she'd already worked it out.** If her thinking runs out of room after she's
  decided which skill to use, she now uses it with the folder from your message instead of giving up. (Anything that
  changes files still shows you the plan and asks first.)
- More room for each answer (2,048 instead of 1,024), so thinking brains reach the point instead of being cut off.

## 0.12.7 (2026-12-06)

- **Uses much less graphics memory (free).** She starts Ollama with three settings: one brain in memory at a time (her
  picture-reading model swaps in and out instead of crowding her brain), a leaner way of reading the conversation, and the
  conversation kept compressed in about half the memory. She restarts Ollama once to switch them on and saves them for your
  Windows account so the Ollama app uses them after a reboot too. She also holds 8,000 words' worth of conversation instead
  of 12,000, which is plenty now that older messages are condensed. (Settings file: brain.low_memory false turns it off.)
- **Claude accounts.** Settings > Claude account: **Sign in to Claude** opens the Claude Console so you can log in to any of
  your accounts and make a key, **Add account…** checks the key with Claude before saving it under a name, and you switch
  with one click (or ask: "use my work Claude account"). Keys stay in config/.env on this PC. Anthropic doesn't allow apps
  like Scarlett to use a claude.ai Pro/Max login, so it's a Console key (pay per use).

## 0.12.6 (2026-12-06)

- **Big jobs are done one step at a time.** Ask for several things at once ("find what's missing, fix the names, move the
  pictures to F:\delete") and she writes a short plan, shows it, then does each step on its own with only what that step
  needs. A small brain no longer loses track or runs out of memory halfway.
- **She keeps the conversation short.** She sees your last few messages in full; anything older is condensed into short
  notes (what you asked, what she did, the folder you're working in). Much less memory, far fewer crashes.
- **Her thinking stays hidden, even when it has no tags.** Some brains reason in plain text ("Okay, let me figure out what
  the user wants…"). She now spots that, hides it, and asks herself for a straight answer instead.
- **Episodes in parts:** "306a" / "306b" become "S03E06 Part 1" / "Part 2" instead of being skipped as a clash. Show names
  with punctuation ("Ed Edd N' Eddy") are understood inside file names. She lists exactly which files she left alone.
- **New: move_extras_out.** "Put the pictures, .nfo files and metadata folders from Family in F:\delete" moves them out
  (same layout inside, nothing deleted, undo puts them back).
- **Update from a zip.** Download a Scarlett-x.y.z.zip and say "update from the zip" (or Settings > Updates > Install from
  zip…). She finds the newest one in Downloads, unzips it, replaces her files, tests herself and restarts; settings, keys,
  history and your own edits stay, and "Undo last update" works the same. She also tells you at start-up when a newer zip is
  waiting in Downloads.

## 0.12.5 (2026-12-06)

- **Her thinking stays private.** Some brains (Qwen3) reason to themselves before answering and it was being shown, and
  read out, as her answer. Now it's hidden. She checks each brain once and remembers how it behaves.
- **No more false "Hold on: I hadn't actually done that yet".** Her reasoning used words like "renamed", which made her
  think she'd claimed something she hadn't done, so she started over.
- **Fewer brain crashes.** Her old reasoning was being sent back with every message until the graphics card ran out of
  memory. It's gone from her history now, long old answers are shortened, and if Ollama does fall over she tries once
  more and then explains what to do instead of showing a raw error.
- **New: name seasons and episodes in one go.** "Name the season folders and episodes in F:\Videos\Series\Cartoons\Family"
  makes every season folder "<Show> Season 1" and every episode "<Show> S01E01" (subtitles follow), across a whole folder
  of shows, one show, or one season. One "Allow this?" with the full list, and "undo that" puts every name back.

## 0.12.4 (2026-12-06)

- **She talks while she types.** Each sentence is read out the moment it's written, instead of waiting for the whole
  answer, on the PC and on the phone. The next sentence is ready while she's still saying the last one, so there are no gaps.
- If her voice is on but can't work (the "Her voice on the PC" add-on or a voice isn't downloaded), she tells you once
  what's missing instead of staying silent.
- She skips code, bullet marks and link addresses when reading out, and a new question or Stop silences the old answer
  straight away.

## 0.12.3 (2026-12-06)

- **You can tell her she got it wrong.** "No, that's wrong", "I meant the other folder", "put it back": she now remembers
  which skills she used last time, on which files, and what they said, so she knows what you're talking about. She says
  what she got wrong, undoes it (renames too), and redoes it your way, or asks one short question if it isn't clear.
- Lasting corrections stick: when you tell her how you like things named or where things go, she saves it (remember or a
  sorting rule) and follows it from then on.
- Follow-ups work: "now do the same for Music" or "no, the mkv one" no longer lose the skills from your last request.
- Before changing files on a vague request she looks first and says in one line what she'll do.

## 0.12.2 (2026-12-05)

- **Publishing to GitHub works from Settings**: Settings > GitHub has a box for a GitHub token and a **Publish this version**
  button (plus Check GitHub). Updates, the phone and other PCs only see versions that are published.
- Fixed why publishing failed: the GitHub copy on your PC (the AI-Assistant folder) had fallen behind GitHub, so GitHub
  refused the code but kept the version tag (that's the stray v0.8.0). Now the copy is brought exactly up to date first, a
  half-finished tag is cleared and redone, and code and tag go up together or not at all.
- **Check now explains itself**: when your version is newer than anything on GitHub it says so, and how to publish it,
  instead of just "up to date".
- Fixed: the Settings page had grown taller than the window, which hid Updates, GitHub and the Save button. It scrolls now,
  and long rows no longer run off the edge.

## 0.12.1 (2026-12-05)

- **Opening apps understands everyday wording**: "open my file explorer", "the calculator app", "wifi settings", "Spotify
  please". She also finds **Microsoft Store apps** (Spotify, Netflix, Xbox…), which weren't found before, plus Windows
  pages like Sound, Display, Bluetooth, Wi-Fi, Windows Update, Recycle Bin and Device Manager.
- New: **set the volume** to a level ("volume to 30"); **save notes and lists** (Documents\Scarlett Notes);
  **write files** anywhere. She never overwrites: an existing file gets a "(2)" copy unless you ask her to add to the end.
- When she can't get online, she says so plainly instead of reporting a technical error.
- Checked every one of her 77 skills: what she's told about each one matches what it accepts, and the read-only ones all run.

## 0.12.0 (2026-12-05)

- **Give her pictures and documents.** On the PC: the 📎 button, or Ctrl+V a picture you copied (Print Screen, Snipping Tool,
  "Copy image") or files copied in Explorer. On the phone: 📎 to pick photos or take one, or send documents. Ask anything:
  "what Pokémon is this?", "read this receipt", "summarise this PDF", "rename this picture to what's in it"…
  Pictures are looked at by her eyes (Gemma 3 on your PC, which downloads by itself the first time, 3.3 GB; or Claude, if
  Claude is her brain). PDFs, Word files and text files are read.
- **"What's on my screen?"** She takes a picture of your screen and looks at it (error messages, what to click…).
- **Claude as her brain (optional)**: Settings > Claude (cloud brain): paste an API key from console.anthropic.com
  and pick Haiku (cheap), Sonnet (best value) or Opus (smartest), then choose Claude under Brain. That makes her as smart as
  the big assistants, pictures included. It's pay per use; your files stay on the PC.
- Settings > Model offers qwen3:4b / 8b / 14b.
- New add-on: PDF & Word reader (setup.bat installs it).

## 0.11.0 (2026-12-05)

- **She can't claim she did something she didn't.** If she says "done", "renamed", "rolled a 6"… without actually using a
  skill, a checker catches it, she says "Hold on: I hadn't actually done that yet", and does it for real (or says she can't).
  Her instructions now say plainly that only skills change things.
- **A smarter default brain: Qwen 3 4B** (it downloads by itself). Llama 3.2 3B, the old default, is poor at using skills and
  gets switched; a brain you chose yourself, like Qwen 3 8B, is kept. She can take up to 10 steps for a request (was 5).
- **Fun skills are on from the start**: dice, coins, pick-for-me, weather, jokes, trivia, Wikipedia, dictionary, NASA,
  currency. They need no download, so there's nothing to turn on (Downloads can turn one off).
- New everyday skills:
  - **Memory**: "remember that my cartoons are on F:", "what do you remember?", "forget …". It's kept for good and she always knows it.
  - **Reminders and timers**: "remind me at 5pm to…", "set a 10 minute timer for the pasta", "what reminders do I have?",
    "cancel…". When one goes off: a pop-up on the PC, a beep, she says it (if her voice is on), and the phone shows and buzzes it.
  - **Calculator**: exact maths, percentages and unit conversions ("15% of 240", "72 f in c", "3.5 miles in km").
  - **Read a web page**: give her a link to summarise or answer questions about.
  - **Clipboard**: "copy that", "what's on my clipboard?" (to explain, fix or translate what you copied).

## 0.10.2 (2026-12-05)

- **She can use all your drives and folders**: no more allowed-folders list to manage. The only places she keeps out of are
  Windows' own system folders (Windows, Program Files, ProgramData…), where moving things could break the PC. She still
  shows you and waits for Allow before moving, renaming, converting or deleting anything. Settings > Your files switches
  back to "only these folders" if you ever want that.

## 0.10.1 (2026-12-05)

- **Clean folder names** (a skill, and a "Just clean folder names" button on Tidy media): renames the folders inside a folder
  to just the series or movie name. Every word gets a capital first letter, spaces replace _ and dots, and years, [tags], (extra
  text), 1080p / DVDrip / Complete Series are dropped. Names are checked online for the show's own spelling (SpongeBob
  SquarePants), and nothing inside the folders changes. You see the new names first; Undo puts the old ones back.
- **Folders she isn't allowed in yet (like F:\Videos): she now asks** "Let me use it?" and adds it when you say yes,
  instead of failing quietly. She never touches Windows' own system folders.
- She explains what went wrong when a request fails, instead of just asking how she can help.

## 0.10.0 (2026-12-05)

- **Tidy media** (a new tab, and the tidy_media skill): the whole job for shows, movies and music, in one go, without needing
  her brain. It looks every title up online (TVmaze, Wikidata, MusicBrainz, plus TMDB if you have a key; no accounts needed),
  renames to short clean names (no more DVDrip / 1080p / x264), and sorts into
  TV Shows > Genre > Show > Season 01 (S01M01-style show movies go at the end of their season),
  Movies > Genre > Movie (Year), and Music > Genre > Artist > "Artist - Song". It converts to mp4 / mp3, checks each new file
  plays all the way through, and only then sends the original to the Recycle Bin. Its report covers missing episodes and
  seasons, a show's movies, other movies in the same series, and what it didn't recognise. Nothing happens until you press
  Do it, and Undo the moves puts everything back.
- **Fixed: she ignored her skills when using Ollama.** Ollama only read 2-4 thousand tokens of each request and silently
  dropped the start: her instructions and her list of skills. She now talks to Ollama directly with room for 12,288, and
  offers the brain only the ~16 skills that fit each request, which small brains handle far better.
- Song tags are read (and fixed) with mutagen, and originals go to the Recycle Bin with Send2Trash (both installed by setup.bat,
  or Downloads > Essentials).

## 0.9.6 (2026-12-05)

- Fixed: the mouse wheel now scrolls any list it's over (Change her look, Downloads, the Start from row), even when the
  pointer is on a button or label inside it. Before, you had to drag the scroll bar.
- Fixed: choosing an option in Change her look no longer jumps the list back to the top.
- New skill: **search the web** (for facts about shows, movies, songs, anything up to date).

## 0.9.5 (2026-12-04)

- Fixed her lumpy hips: they now taper smoothly from her waist into her thighs (following the Hips and Build sliders), and
  shorts have straight hems instead of round lumps.

## 0.9.4 (2026-12-04)

- **Scarlett has her own icon**: her face, on the window, the taskbar, Alt+Tab, the tray and the phone app (it also shows when
  you add the phone app to your home screen).
- setup.bat puts a **Scarlett shortcut on your desktop** with her icon.

## 0.9.3 (2026-12-04)

- Fixed: closing Scarlett with ✕ only hid her by the clock, so she kept running and held her font files. Unzipping a new
  version over her folder then couldn't replace them, and starting her again brought back the old copy.
  - ✕ now closes her completely. To keep her by the clock instead, turn on Settings > "✕ button".
  - Quitting stops everything (tray icon, phone access, voice) and leaves nothing running.
  - Her fonts load from a temporary copy, so the files in her folder are never locked.
- Starting a newer version while an older one is still running closes the old one and takes over automatically.

## 0.9.2 (2026-12-04)

- **New look for buttons, scroll bars and sliders**: glowing neon pictures throughout the PC window. Buttons use one glowing
  bar: blue, green for "go", red for "danger", brighter on hover, dimmed when not available. Scroll bars have glowing arrows,
  a track and a thumb you drag. Sliders have a glowing track that fills up to a round knob.
- The phone app's buttons and sliders use the same pictures. (Phones hide scroll bars, so there's nothing to skin there.)
- They need Pillow (in Downloads > Essentials > Tray icon); without it the plain ones are used.

## 0.9.1 (2026-12-04)

- **Change her look is now part of the PC app**, with no web browser: Settings > Change her look… opens it as a page of the
  window (‹ Back returns to Settings). It has a live preview (Body / Face), Start from (ready-made and saved looks), tabs for
  Body, Face, Eyes, Hair, Makeup, Outfit and Extras, colour swatches plus "Any colour…", sliders (click a name to reset),
  Undo, Random, Save this look… and the 3D model tab (choose her .glb, switch the phone to 3D, remove it).
  "Open the character creator" opens it there too. The phone keeps its own creator in the app.

## 0.9.0 (2026-12-04)

- **Downloads tab**: everything Scarlett doesn't come with, in one place, with a **Download all** button. Downloads run in the
  background one at a time while you keep chatting (or say "download all the add-ons" / "download the weather skill").
  - Essentials: tray icon, hotkey, her animated picture, phone QR code, movie & TV name reader, the converter.
  - Brain: Ollama, plus Llama 3.2 (quick), Qwen 3 (smarter), and Gemma 3 / Moondream, which let her **look at pictures**
    ("what's in this photo?").
  - Voice: **her voice on the PC** (Settings > Her voice: read answers out loud), three voices to pick from, and
    **talking to her on the PC**: a 🎤 button in the chat. Everything works offline.
  - Fun skills: weather, jokes and random facts, a trivia quiz, Wikipedia and a dictionary, NASA's picture of the day,
    a currency converter, dice, coins and "pick for me".
  - Apps: Git (for publishing) and Tailscale (the phone app away from home).
- Downloaded voices and models are kept out of updates and GitHub.

## 0.8.1 (2026-12-04)

- Fixed: Scarlett could freeze while starting, so her window never appeared and starting her again did nothing.
  Her animated picture now runs in the background; if it can't start, the window opens anyway with a short message.
- Starting Scarlett when she's already open brings her window to the front. If the open copy is stuck, she offers to
  close it and start again, instead of doing nothing.
- If the window ever freezes, the log records exactly where; hard crashes go to logs/crash.log.
- `run.bat safe` starts her without the animated picture.
- When publishing to GitHub fails, the log now includes git's own explanation.

## 0.8.0 (2026-12-04)

- **Create-a-Scarlett**, a Sims-style character creator. On the phone: ⚙ > "Change her look". On the PC: Settings >
  "Change her look…". Tabs for Body, Face, Eyes, Hair, Makeup, Outfit and Extras:
  7 hairstyles (long, wavy, bob, pixie, ponytail, braid, bun) and 4 fringes; 7 tops (jacket, T-shirt, tank, blouse, sweater,
  hoodie, dress) with 5 patterns; pants, jeans, skirt or shorts; tights; sneakers, boots or flats; glasses (cat-eye, round,
  oval, square), earrings, necklaces, hats; 27 sliders (height, build, shoulders, waist, hips, head, face, jaw, chin, nose,
  lips, eyes, brows, freckles, blush, lashes, eyeshadow…); any colour. Random, Undo, and saved looks of your own.
- Ready-made looks to start from, including three based on the photos you shared.
- **The headset is now an accessory** (off by default): headset + mic, headphones or earbuds, in any colour.
- Ask her: "change your hair to a blonde bob", "put your glasses on", "open the character creator".
- **Realistic 3D Scarlett**: add a full-body .glb made from a photo in MetaPerson Creator or Avaturn (creator > "Realistic 3D",
  or say "use my 3D model" after downloading it). She blinks, looks around, lip-syncs and gestures with the model's own face
  shapes and skeleton, on the phone and in the creator. The model stays on your PC: never sent to GitHub, never touched by updates.
- The PC window and the phone now draw the cartoon Scarlett from the same file, so she looks the same on both.
- New add-on (installed by setup.bat / the updater): mini-racer.

## 0.7.0 (2026-12-04)

- **Converts files**: video (mp4, mkv, webm, mov, avi, gif clips), music (mp3, m4a, flac, wav, ogg, opus, or the sound
  out of any video) and pictures (jpg, png, webp, bmp, tiff, ico, pdf; iPhone HEIC photos in). Just ask: "convert this
  to mp4", "get the audio out of this video", "make it 25 MB for Discord", "turn my FLAC folder into mp3".
- mkv to mp4 and similar copy the streams without re-encoding: seconds, no quality lost.
- Video encodes on the **Intel Arc graphics card** (Quick Sync, including AV1) when it can, and falls back to the processor.
- Long conversions run in the background; she tells you when each is done, on the PC and on the phone
  ("Conversions" button). "Stop the conversion" cancels one. The original file is never changed.
- New add-ons (installed by setup.bat / the updater): imageio-ffmpeg (FFmpeg) and pillow-heif.

## 0.6.0 (2026-12-03)

- **Scarlett publishes herself to GitHub** from your PC, using your PC's own GitHub sign-in: double-click `publish.bat`,
  or say "publish yourself to GitHub". She puts her files at the top of the repo (leaving out your settings, keys and
  history), tags the version and pushes; GitHub then tests it and builds the release.
- "Check GitHub": the latest change, the newest release, and whether the automatic tests passed.
- Optional: GITHUB_TOKEN in config/.env to sign in with a token instead of the sign-in window.

## 0.5.0 (2026-12-03)

- **Full-body Scarlett** with gestures: she waves hello (and when you tap her), puts a hand to her chin while thinking,
  types on a glowing screen while she works, talks with her hands, clasps her hands to listen, raises a palm to ask
  "Allow this?", throws her arms up when a job's done and shrugs when something fails. She shifts her weight while idle.
- **Choose how she's shown**: Close-up, Full body, or **Auto**, which zooms in smoothly while she talks or listens and
  pulls back to her whole body the rest of the time. Phone: Settings > Show her as. PC: Settings > Show Scarlett.
- The PC avatar panel now fills the height beside the chat.

## 0.4.0 (2026-12-03)

- **Animated Scarlett**: an original animated character on the phone and in the PC window. She breathes, blinks,
  glances around and tilts her head; leans in and nods while listening (her headset light glows green); looks up with
  thinking dots while working things out; moves her lips with her voice (word by word on the phone); smiles when a job
  is done, looks worried when something fails, and raises her brows when she asks "Allow this?". Tap her to say hi.
- **Face mode** on the phone (◉ button): Scarlett fills the screen with captions, made for talking hands-free.
- **Her colours**: pick hair, eyes, skin and outfit in the phone app's Settings; the PC window matches.
- Settings on the PC: show or hide her.

## 0.3.0 (2026-12-03)

- **Tidy folders safely**: sort by type, date, your own rules, or move duplicates to "To delete". She shows the whole plan
  in "Allow this?" first, never deletes or overwrites, and "undo that" puts everything back.
- **Movie and TV library**: looks up every title (TVmaze for shows, TMDB for movies) and sorts them into genre folders
  with clean names; subtitles follow their videos.
- **Library report**: missing episodes by season, new and upcoming episodes, complete shows, movie series you're
  part-way through, duplicate copies, files worth upgrading.
- **Updates**: she checks GitHub daily, shows what's new, backs up, installs, tests herself and rolls back if anything
  fails. Your settings, keys, history and your own edits are always kept.
- Settings: folders she can use, media library location, movie lookup key, updates.

## 0.2.0 (2026-12-03)

- **Phone app** for Android: chat, talk with the mic, spoken replies, quick buttons, "Allow this?" on the phone.
  Works anywhere through Tailscale; pairing by QR code.
- PC-control skills: lock, media keys, volume, sleep, restart and shut down (with a 60-second countdown).

## 0.1.0 (2026-12-03)

- First version: Scarlett's chat window with its own local brain (Ollama), 11 starter skills, your own scripts,
  tray icon, Ctrl+Alt+Space hotkey, logs and tests.
