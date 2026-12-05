# Changelog

Each version's notes are what Scarlett shows you before she updates herself.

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
