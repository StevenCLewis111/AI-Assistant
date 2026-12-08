# Changelog

Each version's notes are what Scarlett shows you before she updates herself.

## 0.12.38 (2026-12-07)

- **Organize a folder for Retro TV, in one go.** A new button on the Review tab: pick the folder, say what you want
  (videos, music, genre folders, convert what Retro TV can't play, a size such as 720p, where replaced originals go),
  and every file in it shows on the Review tab with its new name and place before anything moves.
  - Files she can't identify show too (unticked): name them there and tick them.
  - Videos bigger than the size you pick are made that size; smaller ones stay as they are.
  - Each converted copy is checked (same length, plays to the end) before its original goes to your delete folder.
- **Replace originals with converted copies**, as a button too, with a size check: a 1080p copy when you wanted 720p is
  flagged "convert again at 720p first". Converting at 720p now redoes bigger copies instead of skipping them.
- **The Review tab is clearer.** Files show before folders, a new List view shows every change on one line each, and
  when Do it is greyed out it says why.
- **Cover art is off until you turn it on** (Library tab switch). Off means nothing is downloaded or placed.
- **Scarlett now has her own folder on GitHub.** The Retro TV Emulator Organizer is a separate program in the same
  repo. Scarlett publishes into Scarlett/ with tags like scarlett-v0.12.38. Updates only pick Scarlett's releases, and
  she can run beside the Organizer.

## 0.12.37 (2026-12-07)

- **No more lag while she looks through your library.** Her first look reads the name of every video and song on the
  drive, and that reading is slow work that crowded out her window.
  - **Each file is read once.** She remembers what each one is by its size and date, so later looks only read new or
    changed files and take seconds instead of minutes.
  - **Her window comes first.** She pauses for a moment after each file she reads, and her window gets a turn more
    often whenever background work runs.
  - **She waits 2 minutes after starting** before she begins looking, so she's quick right when you open her.
- **Folder lists show each video's resolution and length** ("Bolt.mp4 (…, 1.1 GB, 1080p, 1:36:12)"), and folders are
  listed first, A to Z, with everything in the folder (up to 200) instead of the newest 40.

## 0.12.36 (2026-12-07)

- **Replace originals with converted copies, properly.** After a conversion, ask her to put the new copies where the
  originals were and move the originals out, and she does it as one checked job:
  - **Pairing:** each converted mp4 is matched with its original by name. She looks in the "Converted (mp4)" folder
    and in any other folder you name (if copies were moved somewhere else).
  - **Checking each copy first:** the same length as the original (within 2 seconds), the end of the file plays, and
    it really is a video. A copy that fails stays unticked with the reason, and its original stays where it is.
  - **On the Review tab:** every file with its type, picture size (1080p, 720p…), length and file size, before and
    after. The mp4 goes where the original was, under its name. The original goes into your delete folder with the
    same folder layout. Extra copies ("Elemental (2).mp4") go to "Duplicate copies".
  - **Undo:** "undo that" puts everything back.
- **Much less lag:**
  - Her first look through your library stopped on a song tagged "Bonus CD" as its disc number, then started over
    every hour, re-reading every file on the drive. Fixed.
  - The Library tab was checking drives D: to H: every two seconds, and a DVD drive made each check stall the
    window. She now never asks a DVD or network drive.
  - The Library tab only refreshes while it's showing, at most every few seconds, instead of redrawing everything
    after each lookup.
  - Listening to songs and reading video frames (to tell what something is) only happens on its own while you've
    stepped away from the PC. **Listen & watch** on the Library tab still does it straight away.

## 0.12.35 (2026-12-07)

- **Writing to her no longer throws her plan away.** A message you send while a plan waits on the Review tab used to count
  as "No", and the plan disappeared. Now the plan stays there and **Do it** still works. She reads your message, and if
  you want it different she makes a new plan, which replaces the old one. Only **Cancel** (or Stop) throws a plan away.
  When you press Do it later, the full report of what she did still comes in the chat.
- **She doesn't open folders one by one any more.** Her organizing skills already look inside every folder and the
  folders inside those, and list everything on the Review tab. She now calls them once on the folder you named, instead
  of listing folders herself first.
- **Years only when they're needed.** Movie names get no year, unless two movies share the name (remakes like The Lion
  King 1994 and 2019, or two of the same name in your library). Then each keeps its year. Her title list tells her which
  names are shared. Used by renaming movie files, folder names, Tidy and the series folders.
- **Naming… : a small panel of choices** (on the Library and Review tabs):
  - Years in movie names: only when two share a name · always · never
  - Movies in a series: numbered "01. Iron Man" · not numbered
  - Episode names: with the title · just "Show S01E05"
  - Season folders: "Show Season 1" · "Season 1" · "Season 01"
  - Songs: numbered "01 - Song" · just the song name
  You can also tell her ("no years on my movies") and she changes it.

## 0.12.34 (2026-12-07)

- **She organizes for your Retro TV Emulator.** Her instructions now include what the emulator expects (read from its
  README and its scanner), and her organizing follows it:
  - **TV:** TV Shows\<Show>\<Show> Season 1\<Show> S01E05 - <Episode title>. A show's movies get S01M01 (season 1's
    first movie), so they play after that season's episodes.
  - **Movies:** a film series goes together in "<Series> Movies", numbered in release order: "01. Iron Man (2008)",
    "02. Iron Man 2 (2010)". This applies to Tidy and to "group movie series", and the films already in the folder are
    numbered too. Each series sits in one genre folder.
  - **Music:** Music\<Artist>\<Album>\01 - <Song>, with the proper artist, album and song names and track numbers
    (MusicBrainz).
  - **Converting:** only what the emulator can't play is converted (.vob, .divx, .rmvb, .opus, .ape…). MP4 MKV AVI MOV
    WEBM M4V WMV FLV MPG MPEG TS M2TS, and MP3 WAV OGG FLAC M4A AAC WMA, are left as they are.
  - **Captions, a cover and an .nfo with the same name as a video** always go with it when it's moved or renamed, even
    if her plan didn't list them. The emulator only finds captions with the video's exact name.
- **The Library tab: every movie, TV show and album you have.**
  - **What it shows:** each one's cover, its proper title, year, rating, genres, length, director and cast, series and
    number in it, and IMDb number. Shows also get their network, years and the seasons and episodes you have; albums
    get every song. Search, click a column to sort, and pick one to see everything.
  - **Gathering:** she does it in the background a little at a time, pausing while you game. **Folders…** says where
    your videos and music are; **Look now** starts straight away.
  - **Fixing:** **Fix…** changes anything she got wrong, and your word wins from then on. A rating or genre you set
    there is also what the cartoon and genre sorts go by.
  - **Asking her:** you can ask about it in the chat: "what PG movies do I have?", "how many seasons of X?".
- **She already knows the titles.** She keeps her own list of every movie and TV show (from IMDb's free lists, about
  250 MB, fetched once a month in the background). Most names she recognizes straight away, with no searching.
- **When she isn't sure, she asks you.** If two or more titles could be it (The Lion King 1994 or 2019), it goes under
  **Needs you** on the Library tab with her best guesses as buttons. One click settles it, and she remembers your answer
  for that name everywhere. **None of these: type it…** takes a title and year, or a pasted IMDb number or link,
  Wikipedia link or TVmaze link, and she looks up exactly that one. She says in the chat when something needs you.
- **When a name doesn't say what it is, she listens and watches.**
  - **Songs:** she listens to about 40 seconds and writes down the lyrics (Whisper), searches them, and checks the song
    on MusicBrainz. If you add a free AcoustID key, she matches the sound itself first.
  - **Videos:** she reads the title card and the end credits, and if that doesn't do it, she listens to the dialogue
    and searches the quote.
  - **When it happens:** on its own for anything the Library can't find, or with **Listen & watch** on the Library tab.
    You can also ask her to identify a file. Reading text uses the new **Read text in videos** add-on (Downloads tab),
    or her picture brain if you have one; listening uses **Talk to her on the PC**.
- **Grab cover art (Library tab, off until you turn it on).** Each video and song gets its cover beside it with the same
  name ("Shrek (2001).jpg" by "Shrek (2001).mkv"). Episodes get their season's poster. The cover is renamed and moved
  with its video, and never put on the Delete list.
- **Movie folders: keep together, or take the video out.** On the Review tab, right-click a movie folder (a video with
  captions, .txt files, a data folder…):
  - **Keep the folder together:** everything in it moves.
  - **Take the video out:** just the video moves, named after its folder, and the rest goes on the Delete list, ticked.
  - **Take the video and its subtitles out:** the same, with the captions coming along.
  She starts with whichever you chose last time.
- **Every pop-up is inside her window, with no title bar.** Past chats, "Delete this?" questions, reminders, adding a
  Claude account, picking folders and files (her own folder browser), naming a new folder, saving a look, picking a
  colour and choosing a 3D model all appear inside her window. Only "Scarlett couldn't start" and "she's already
  running" still use Windows' own boxes, because her window doesn't exist yet when those show.

## 0.12.33 (2026-12-07)

- **A name ends at the first release tag, even in brackets.** Everything after DVDRip, 1080p, x264, BluRay, a release
  year and so on is the uploader or more tags, even words she doesn't know. Before, a tag in brackets was taken out
  and the words after it stayed in the name:
  - "Shrek (DVDrip) Gigglebox Uploads" → Shrek (was "Shrek Gigglebox Uploads")
  - "Up [1080p] By JoeBob" → Up
  - "The Matrix (1999) [BluRay] [YTS.MX] extra words" → The Matrix
  Real titles stay whole: Blade Runner 2049, Iron Man Movies, Live Free or Die Hard.
- **She learns uploader names.** Made-up names that come after a tag (JoeBob, xXMovieKingXx, Gigglebox99, RARBG) are
  remembered. The next name that ends with one loses it even with no tag in front: "Up JoeBob" → Up. Ordinary words
  (Movies, Collection, Uploads) are never learned, so a title never loses a real word.
- **Videos and music first.** Her instructions now say her main job is your videos and music. When she organizes a
  folder she works on those and the folders that hold them. Subtitles, posters, .nfo and .txt files go with the video
  next to them (pictures, .nfo and .txt with the same name now travel with their video, like subtitles) or onto the
  Delete list. Documents, pictures and other files are left alone unless you ask for them by name. On the Review tab,
  files that aren't videos, songs or folders are hidden behind **Show other files** (they still go where the plan says).

## 0.12.32 (2026-12-07)

- **Pick a video size when converting: 1080p, 720p and more.** Say "convert it to 720p" (or 4K, 1440p, 1080p, 480p,
  360p, "full HD", "HD"), or pick it on the Review tab. A folder conversion has a **Size** row there: Keep · 2160p (4K)
  · 1440p · 1080p · 720p · 480p · 360p. Each video's line shows its size now and what it becomes (1080p → 720p).
  - **Only bigger videos are made smaller.** A video already at that size or smaller keeps its own size (it says
    "kept: never made bigger"). Nothing is ever stretched bigger.
  - A single file made smaller gets the size in its name, e.g. "Holiday (720p).mp4", so it never replaces the original.
- **The Review tab shows every folder in the folder you gave her.** Give her F:\Videos and you can open any folder
  under it, all the way up to F:\Videos, and drag things into it, not only into the folders in her plan. Her plan's
  folders start open; the rest start closed with a ▸ and fill in when you open them, so a big library stays quick.
- **Fixed:** folder conversions showed a stray "." folder on the Review tab instead of "Converted (mp4)".

## 0.12.31 (2026-12-07)

- **The Review tab, rebuilt.** (Some builds sent as 0.12.30 already had parts of this; this is the finished version.)
  No more pop-up. When she has a plan
  to move, rename or convert things (cartoons, genres, movie series, file names, episodes, folder names, tidying,
  converting a folder, a move or a rename), she takes you to the new **Review** tab. It gets a ● while it waits, and
  nothing happens until you press **Do it**.
  - **Everything is listed, no "… and 15 more".** It's a folder tree like Explorer: Movies ▸ Cartoons ▸ Family ▸
    Shrek Movies, each folder with your blue folder icon and how many things go in it. Click the arrows to open or
    close a folder. Videos and songs have the cone icon and other files a page, so you can tell folders, media and
    files apart. Switch between **Where it goes** and **Where it is now**.
  - **Change anything right there**, instead of renaming files one by one in Explorer:
    - Drag things onto the folder they should go in. Every folder in her plan stays in the list, even when emptied,
      so you can drag things back.
    - Double-click a name to rename it (the file type is kept).
    - Right-click for a new folder ("New folder here…", or one that what you selected goes into), Move to folder…,
      Put back how she had it, and open or close all folders.
    - Untick ✓ (or press Delete) to leave something where it is.
    - A video's subtitles follow its new name and folder.
  - **The Delete list (under the plan).** What her plan leaves behind, sorted by type: old folders with nothing worth
    keeping, pictures (posters, covers), info and junk files (.nfo, .txt, links), sample and trailer videos,
    subtitles (.srt, .sub), and anything else. Nothing on it is ticked unless you tick it. Tick one, or tick a type to
    tick all of that type. You can drag anything from the plan onto it (an old folder too, from "Where it is now"),
    or drag it back out to keep it. Ticked things go to the **Recycle Bin** (never deleted for good) after she's done.
    A real video or song is never offered. If you drag in a folder that still has one, it warns you. She remembers
    which types you always tick and ticks them for you next time.
  - **She does it your way, and learns.** Your changes are what gets done, and she remembers them. The next plan with
    that movie puts it where you did (marked ↺). A name you corrected ("Spider-Man", not "Spiderman") is used again
    wherever it comes up. Moving a cartoon between Family and Adult sets its rating, and moving a movie to another
    genre folder sets its genre.
  - **Afterwards, the whole list in the chat.** What she did, grouped by folder: every item, its new name and where it
    came from, what you left where it was, anything that didn't move (and why), and everything sent to the Recycle Bin.
  - Pressing Cancel, Stop, or sending her a message instead counts as No, as before.
- **Spell check when you type to her.** Misspelled words in the message box get a red underline a moment after you
  finish them (never the word you're still typing). Right-click one: the fixes are at the top, then "Add to dictionary"
  (kept for good) or "Ignore". It leaves alone names and titles with a capital letter (Shrek, Akira), episode codes and
  numbers (S02E05, 1080p), folder paths, file names and links. It works offline. Right-click → "Turn spell check off"
  if you'd rather not have it. On the phone, the message box uses your phone's own spell check and autocorrect.


## 0.12.30 (2026-12-07)

- **Your conversations are kept, and you can go back to them.** When she starts, she opens the chat you were in last,
  so you carry on where you left off. She remembers it too: what you say next is added to that chat.
  - **＋ New chat** (above the conversation) starts a fresh one.
  - **Past chats** lists every conversation with its date and your first message. Search them, double-click one to open
    it and carry on, or delete one you don't want.
  - Old messages keep the time they were said; ones from an earlier day show the date too.
- **Conversions carry on after she restarts.** Unfinished conversions are written down. When she comes back up, she
  starts them again and says so in the chat.
  - Files a folder conversion had already finished are kept and skipped, not redone.
  - The file that was half done starts over. A video is written as "name.converting.mp4" and only gets its real name
    once it's whole, so a half-made file is never mistaken for a finished one.
  - Closing her stops FFmpeg too, so nothing keeps running on its own after she's gone.
  - A conversion you stopped on purpose isn't started again.
- **Her plans open on a Review tab, and you can change them before she starts.** No more "Allow this?" pop-up: her
  plan opens on the new Review tab, where you can rename things, change where they go, or leave them where they are,
  before you press Do it. She remembers your changes for next time.

## 0.12.29 (2026-12-07)

- **You can watch each conversion in the chat.** While a file converts, the chat shows its name, the folder it's in and a
  load bar that fills as it goes, with the speed, the time left and whether it's on the graphics card or the processor.
  A folder also says which file it's on ("file 3 of 12"). A conversion waiting its turn says what it's waiting for. When
  it's done, the line turns into a ✓ with the new file's name, size and where it went.
- **Faster conversions.**
  - **Her own brain no longer slows her down.** When she checked how busy the PC was, her brain (Ollama) counted as
    "other programs". So while it was thinking she slowed herself to the gentle level: half the cores, low priority,
    one job at a time. That's a big part of why a file could sit at 1% for minutes. Her brain now counts as her.
  - **The whole picture stays on the graphics card.** The first try now decodes, converts and encodes on the Arc without
    copying every frame through the processor. If that doesn't work for a file, the old ways are still tried after it.
  - **Her brain always steps off the graphics card while it converts**, not only at full speed. A 14b brain and the
    encoder don't both fit in 6 GB.
  - **No wasted tries.** If FFmpeg was built without Intel Quick Sync, she goes straight to the processor and notes it in
    the log. A try that makes no progress for 2½ minutes is stopped and the next way is tried.
  - **She starts straight away.** She doesn't ask "should I?" in words before converting; the originals are always
    kept, and a folder still shows its "Allow this?" box. Each extra question cost a full trip through her brain.
- **Her mouth only moves while she's actually speaking.** It used to move as soon as text arrived, and keep going after
  her voice finished. Now it follows her voice, sentence by sentence, on the PC and the phone.
- **Her wand is in front of her.** It was drawn before her arms, so parts of her body covered it. It's now in her hand,
  above her arm and sleeve.

## 0.12.28 (2026-12-07)

- **Buttons are never squeezed or cut off.** When a row of buttons didn't have room, the last ones were squashed: on Change
  her look, "↶ Undo" was squeezed to nothing and Random was cut in half, and "3D model" ran off the end of the tabs.
  Rows now wrap onto the next line instead, with every button at its full size:
  - Change her look: the top row (Back, Undo, Random, Save this look…, Back to The Scarlett Witch) and the tabs (Body …
    3D model).
  - Settings and the other pages: rows that wrapped could still push a button past the edge (the second line widened the
    first one's columns, e.g. "Update now"). Each line is laid out on its own now.
  Checked on every page, at the normal size and the smallest, by measuring every button against the size it needs.

## 0.12.27 (2026-12-07)

- **She throttles herself.** No more speed setting to manage: every few seconds she looks at the PC and decides.
  - **Full speed** when nothing else is busy, or you've stepped away: every core, above-normal priority, the graphics card
    decodes and encodes, two jobs at once, and her brain steps off the graphics card while it converts.
  - **Balanced** when other programs are using a fair share of the processor, or a laptop is on battery.
  - **Gentle** when a game or full-screen video is in front, or other programs are working the processor hard.
  She backs off at once and speeds up again once things have stayed quiet. A conversion that's already running changes
  priority on the spot. Her own work (and FFmpeg's) doesn't count as "busy", so she doesn't slow herself down.
- The Speed buttons in Settings and the "full speed / slow down" chat command are gone: forcing full speed while other
  things run is what slows a PC down. Settings shows what she's chosen and why, and so does the live conversion line
  ("… · full speed (nothing else is busy)").

## 0.12.26 (2026-12-07)

- **Speed: one setting for everything** (Settings > Speed, or tell her "full speed", "slow down", "I'm gaming"):
  - **Full speed** (the default): FFmpeg uses every core at above-normal priority, the graphics card decodes the video as
    well as encoding it, two jobs run at once, and her brain steps off the graphics card while it converts (qwen3:14b
    doesn't fit in the A380's 6 GB with the encoder beside it; it loads again for your next question).
  - **Balanced**: one job at a time, normal priority; the PC stays responsive.
  - **Gentle**: half the cores at low priority, slower lookups, a calmer animation: for when you're using the PC.
- **You can see how fast a conversion is going.** A live line under the conversation while anything converts:
  "⟳ Convert Holiday.mkv to mp4: 48% · 4.2× real time · about 2 min left · on the graphics card". "How's the conversion
  going?" gives the same. If one runs slower than real time, the log says so with the exact command (so a slow one can't
  hide again).
- **Timestamps** on every message, on the PC and the phone.
- **Her name comes back after you interrupt.** When you send a message while she's answering, she now picks up under her
  own name and the time, instead of carrying on under yours (on the phone too: a new reply bubble).
- **The window doesn't shrink past where everything fits** (780 × 560), and at that size nothing spills out of its box:
  Downloads shows each description under its name, Settings' long notes wrap inside their box, and the hint under the
  typing box wraps instead of being cut off.
- **Your clipboard is left alone.** Whatever you'd copied is still there after she starts or her window comes up (if it got
  emptied, she puts it back), and text you copy *from* her goes straight onto the Windows clipboard, so it isn't lost when
  she closes or restarts for an update.

## 0.12.25 (2026-12-06)

- **More room for her.** Her panel now takes 40% of the chat page instead of a thin strip, and there's a bar between
  the conversation and her: drag it to give her more or less room. She remembers where you left it.
- **She fills her panel.** Her camera used to keep space above her for the broom even while she stood, so she only
  filled the bottom half. Now it only makes that room while she's actually flying.
- **Nothing gets cut off in a small window.**
  - Rows of buttons and boxes wrap onto the next line instead of running off the right edge (the tabs too).
  - Text wraps to the width it really has.
  - Send, Stop, the mic and the paperclip always stay in view beside the typing box.
  - Settings' Save / Test the brain / Open settings file stay at the bottom, always visible, while the rest scrolls.
  - The Phone page scrolls, and the pairing code moves under the controls when there isn't room beside them.
  - Downloads' descriptions wrap to fit instead of being cut off.

## 0.12.24 (2026-12-06)

- **She's dressed as a witch.** New in her character creator (and on her now, keeping your face, hair and body):
  a witch hat (its tip bends and sways), a witch dress with a pointed collar, sash and bell sleeves, a cape that ripples,
  striped tights, buckle boots with curled toes, a moon pendant, and a wand whose star sparkles while she works. There's a
  ready-made "Witch" look under "Start from" too.
- **The hat sits over her hair.** With the witch hat on, her hair tucks under the brim instead of poking out above it,
  and the hat is drawn after every bit of hair.
- **A flying broom.** She sits side-saddle on it, feet swinging, hands on the handle, bobbing gently with sparkles
  trailing from the bristles. Scene > Broom: Standing, Flies while she works (she takes off when she thinks or works),
  or Always flying.
- **A room instead of a void.** Scene > Room: a witch's room (stone walls, a moonlit window, glowing potions, candles, a
  bubbling cauldron, a bat now and then), a living room with a crackling fireplace, a bedroom, an office, outside (a
  sunny meadow with drifting clouds), or plain. The room moves with the camera and she casts a shadow on the floor.
- **Hands.** Real hands with four fingers and a thumb instead of round nubs: open when she waves or cheers, relaxed
  otherwise, holding the wand or the broom.

## 0.12.23 (2026-12-06)

- **Your saved looks (and all your settings) can't be wiped any more.** Two things could clear them:
  - The phone's character creator sent its whole list of saved looks each time you saved one. If it hadn't loaded your
    list from the PC first, saving one look replaced all the others. Now it only adds (or takes away) the one you chose,
    and your others stay whatever the phone sends.
  - When she starts, two copies of her run for a moment. If one read the settings file just as the other wrote it,
    Windows could refuse, and she took the file as broken and wrote blank defaults over it: saved looks, names, folders,
    all gone. Now she tries again, falls back to a copy of your last good settings (settings.json.bak, made at every
    save), keeps a damaged file aside instead of overwriting it, and never writes blank settings over yours.
  - The update zips from 0.12.19 on also carried a blank settings file. Updating from inside her never used it (your
    settings are always kept), but copying such a zip over her folder by hand would have replaced yours. This one doesn't
    carry it.
- **She's The Scarlett Witch.** Your name for her changes to The Scarlett Witch (if you'd named her something else, that
  stays). Settings has a new **Her name** box to change it any time.
- **Settings is the last tab**, after Theme: Chat, Downloads, Phone, Log, Theme, Settings.

## 0.12.22 (2026-12-06)

- **She opens folders and checks every movie in them.** Your genre folders ("Action And Adventure And Western",
  "Disaster And Horror And Thriller", "Holiday", "Zombie Movies") and folders of unrelated films ("Disney Movie
  Collection") were each judged as if they were one movie, so the cartoons inside were never found. Now she tells three
  kinds of folder apart:
  - a **movie** (one film, maybe in parts): moved whole,
  - a **collection** (films of one series: "Kill Bill Movies"): kept together and moved whole,
  - a **group** (unrelated films, like a genre folder): opened, and every film inside checked on its own.
  A collection that mixes cartoons and live-action is left as it is and listed.
- **Series stay together, in "<Series> Movies".** When cartoons arrive in Family or Adult, films of one series go into
  one folder: Kung Fu Panda and Kung Fu Panda 2 -> "Kung Fu Panda Movies" (with one that's already there). A collection
  with another name ("Shrek 1, 2, 3, 4 - Complete Collection 2001-2010") arrives as "Shrek Movies".
  New skill for the whole library: "put each movie series in F:\Videos\Movies in its own folder" gathers Iron Man,
  Iron Man 2 and Iron Man 3 into "Iron Man Movies" everywhere, genre folders included.
- **Far better lookups.** She now searches Wikipedia first (it copes with messy names) and reads the page's first line,
  which says it plainly: "Monsters vs. Aliens is a 2009 American *animated* film"; "Space Jam is a … *live-action/animated*
  film" (not a cartoon); "Sausage Party is a 2016 *adult animated* film". She also goes slower, so Wikipedia and Wikidata
  don't turn her away, and a lookup that couldn't get through is said so ("couldn't reach the lookup sites") instead of
  being saved as "not found" for a week.
- **What she finds is saved for the next job.** Each movie's genres, whether it's animated, and its rating are kept after
  the first lookup, so sorting by genre after sorting cartoons (or running either again) doesn't look anything up twice.
- **Cleaner names**: "AAC5 1", "DDP5 1", a release group like "-DEPRiVED" and "M01" come off ("The Bobs Burgers Movie").
- The update zip no longer carries test files in its logs folder (updates from inside Scarlett never copied them).

## 0.12.21 (2026-12-06)

- **Send a message while she's working.** No need to stop her first: type and press Enter (Send stays on, on the PC and
  on your phone). She reads it straight away, in the same conversation, with everything she's done so far:
  - whatever she's writing stops there,
  - a skill she was *about* to run doesn't run (your message may be correcting it),
  - a long lookup (like the cartoon or genre sort) stops before anything moves,
  - an open "Allow this?" box counts as No,
  - and if it arrives just as she finishes, she answers it next.
  It shows in the chat as "(sent while she was working: she'll read it now)".
- **Esc stops her**, and Stop now also closes an open "Allow this?" box (as No).

## 0.12.20 (2026-12-06)

- **Cartoon lookups find far more.** She was marking almost everything "not found" or "can't tell":
  - She only accepted an exact title, so "Dr Seuss How The Grinch Stole Christmas" never matched "How the Grinch Stole
    Christmas!". Now she uses Wikidata's full search, drops "Disney's", "Dr Seuss", "Pixar"… from the front, and picks the
    closest film by name and year. Sequels don't mix ("Shrek" isn't "Shrek 2") and a book or a character isn't taken for
    the film.
  - A movie that isn't found by its folder's name is tried by its file's name.
  - Ratings come from the MPA rating, then the British (BBFC), then the German (FSK) one. With a free TMDB key in
    Settings, TMDB's US rating comes first: that's the most complete.
  - Misses from before are tried again (they used to stick for 60 days).
- **She decides instead of asking you.** A cartoon with no rating anywhere goes to Family ("guessed family" in the plan,
  so you can spot them); children's films count as family. The plan no longer tells her to ask you about each one, and
  she's told not to: she runs the sort on the folder you name. (media.unrated_cartoons = ask turns guessing off.)
- **Pointing her at the Cartoons folder works.** "Sort F:\Videos\Movies\Cartoons by rating" used to look for a Cartoons
  folder *inside* it. Now she sorts the loose ones there and re-checks what's already in Family and Adult: a movie moves
  only when a real rating says it's in the wrong one (an R in Family, a G in Adult), never on a guess.

## 0.12.19 (2026-12-06)

- **Right-click menus.** Right-click any text box for Cut, Copy, Paste, Delete and Select all (greyed out when there's
  nothing to copy or paste).
  - In the box you type in: also Undo and Redo (Ctrl+Z / Ctrl+Y now work there too), and Paste attaches a copied picture,
    the same as Ctrl+V.
  - In the conversation: Copy what you've selected, Copy this message (the whole message you clicked on), Copy the whole
    chat, and Reply quoting this.
  - In Settings, the Log and the "Allow this?" box: Copy and Select all. Password and key boxes never copy their contents.
  - Ctrl+A selects everything in any box.

## 0.12.18 (2026-12-06)

- **She no longer stops on a promise.** She'd look at a folder, say "Next, I'll sort these by rating. Let's begin…", and
  end there, and nothing happened (three times in a row this morning). Now, when a reply ends on what she's *about* to
  do, she's sent straight back to do it with a skill ("Keeping going…"), or to say plainly what she can't do. A reply
  that ends by asking you something ("Would you like me to go ahead?") still waits for you.
- **New: find the cartoons and sort them by rating.** "Find all the cartoons in F:\Videos\Movies and put them in
  Cartoons, family friendly or mature" looks every movie up one by one (shown live), anywhere in the folder, inside
  genre folders too: is it animated, and what's it rated? G and PG go to Cartoons\Family; PG-13, R and adult animation
  go to Cartoons\Adult. Whole folders move, a collection moves as one, and loose videos already in Cartoons get sorted.
  Live-action films with a cartoon scene (Mary Poppins, Enchanted) aren't counted as cartoons. Ones she can't tell stay
  where they are and are listed, and what you've already put in Family or Adult stays there. Correct her with "Shrek is
  family", "Heavy Metal is adult" or "Enchanted isn't a cartoon": she remembers. To count PG-13 as family, set
  media.family_up_to to PG-13.
- **Junk .txt files go with the other extras.** "Move the .txt files to F:\Delete" now moves the torrent notes
  ("Downloaded from torrentgalaxy.to.txt"), .exe and .torrent files along with .nfo files and pictures, and you can
  name any others ("also *.log"). Before, she ran the duplicate finder on F:\Delete instead.

## 0.12.17 (2026-12-06)

A check-up of everything that names, renames and converts, against how Plex, Jellyfin, Kodi and Windows want names and
how FFmpeg should convert. Fixed:

- **Titles with numbers stay whole.** "Blade Runner 2049 (2017)" was cut to "Blade Runner", and "1984 (1984)" kept both
  years. The release year is now the one in brackets, or the last one; year ranges like 1940-1958 go as a pair.
- **Titles look like the movie databases write them.** "The Lord of the Rings", "Back to the Future", "Live Free or Die
  Hard", "Spider-Man Across the Spider-Verse"; a "The" that starts a subtitle keeps its capital ("Mad Max 2 The Road
  Warrior"). iCarly and eBay keep their small first letter. S.H.I.E.L.D and S.W.A.T keep their dots, "Fast.&.Furious" becomes
  "Fast & Furious", and garbled letters from the wrong code page are fixed ("AmÃ©lie" -> "Amélie").
- **Subtitles get names your media server reads.** "English.srt", "2_English.srt" or "movie.English.HI.srt" become
  "Movie.en.srt", "Movie.en.sdh.srt", "Movie.en.forced.srt", "Movie.es.srt". Subtitles in a movie's Subs folder come out
  beside the movie with the right names.
- **Seasons and episodes.** "Specials" is season 0 (and keeps its name), "Season One" is season 1, and episode numbers
  past 999 work (One Piece E1071).
- **Music.** "1-05 - Artist - Song" (disc 1, track 5) reads right, and "(Official 4K Video)" no longer leaves "(Official"
  behind.
- **Names Windows refuses.** A file can't be called CON, AUX, NUL, COM1… (she adds _), names never end in a dot or space,
  and very long names are shortened, keeping the extension.
- **Converting keeps more and redoes less.** Every sound track is kept (other languages, commentary), not just the first,
  and 5.1 sound gets enough room. When the picture already plays in MP4 but the sound doesn't (DTS, TrueHD, FLAC), only the
  sound is re-encoded: the picture is copied untouched, so it's fast and loses nothing. Text subtitles are kept; she tells
  you when picture subtitles (Blu-ray) couldn't fit in an MP4 and suggests mkv, which keeps everything (fonts included).

## 0.12.16 (2026-12-06)

- **Watch her look each movie up.** While she sorts movies by genre, the chat (and your phone) shows every lookup as it
  happens: "12 of 52: The Matrix -> Sci-Fi", "13 of 52: Home Video 2003 -> not found". Other long skills can report
  progress the same way. Stop works in the middle, and nothing moves until you've said yes.
- **Tell her the right genre.** Press No on the plan and say "put Shrek in Comedy" (as many as you like), then ask her to
  sort again: she shows the new plan with your choices. She remembers them for next time, they win over what's found
  online, and a movie that's already in another genre folder moves to the one you said. "Put Shrek back to auto" forgets it.

## 0.12.15 (2026-12-06)

- **New: sort movies into genre folders.** "Make genre folders in F:\Videos\Movies and sort my movies by genre" makes
  Action, Comedy, Sci-Fi… folders right inside your movie folder and moves each movie in. A movie's whole folder moves
  (file, subtitles, extras). A folder holding several movies (a collection, or films in their own folders inside it) moves
  as one, to the genre most of its films share. Videos loose in the folder move with their subtitles. Genres come from
  TMDB (with a key) or Wikidata; anything it can't find stays where it is and is listed, TV shows are skipped, and genre
  folders already there are used rather than sorted again. One "Allow this?" with the whole plan; "undo that" puts it all back.

## 0.12.14 (2026-12-06)

- **Every release tag comes out of names.** One shared cleaner (tools/name_tags.py) now handles folder names, movie files,
  tidying and songs, and knows them all:
  - Video: source (WEB-DL, WEBRip, BluRay, BDRip, BRRip, DVDRip, HDTV, CAM, TS/Telesync, SCR/Screener, REMUX), resolution
    (480p to 2160p, 4K, 8K, SD, HD, UHD), video codec (x264, H.264, AVC, x265, H.265, HEVC, AV1, VP9, XviD, DivX), dynamic
    range (HDR, HDR10, HDR10+, DV/Dolby Vision, HLG, SDR, 10bit, 8bit), audio (AAC, AC3, EAC3/DDP, DTS, DTS-HD MA, TrueHD,
    Atmos, FLAC, MP3, 2.0/5.1/7.1), editions (Extended, Directors Cut, Unrated, Theatrical, IMAX, Criterion, Remastered,
    REPACK, PROPER), language (DUAL, MULTI, DUBBED, SUBBED, HC/Hardcoded, ENG, SPA) and release groups (-YTS, -SPARKS,
    -RARBG, [HorribleSubs], [YTS.MX]).
  - Music: bitrate and sample rate (320/256/192/128kbps, V0, V2, CBR, VBR, 16/24bit, 44.1/96/192kHz), format (FLAC, ALAC,
    WAV, AIFF, MP3, AAC, OGG, OPUS, M4A), source (CD, CDRip, WEB, Vinyl, LP, SACD, DAT, Cassette) and versions (Remix,
    Radio Edit, Extended Mix, Instrumental, Acapella, Acoustic, Live, Demo, Explicit, Clean, Remastered).
  - Real titles stay whole: words that are also tags (Live, Clean, Cam, Extended, Web…) only go when they're clearly tags,
    so "Live Free or Die Hard", "Extended Family", "Blade Runner 2049" and "2001 A Space Odyssey" keep their names.

## 0.12.13 (2026-12-06)

- **"Allow this?" can't get lost any more.** If her window was minimized when she asked, Windows put the question
  off-screen (a minimized window sits 32,000 pixels away), and since she waits for your answer, her window wouldn't
  respond: she looked stuck. Now she brings her window back first, puts the question in the middle of it (and never off
  the screen), keeps it in front, beeps once, and brings it back again if you minimize and restore her. The same goes for
  the "Add a Claude account" box.

## 0.12.12 (2026-12-06)

- **New: name the movie files, not just the folders.** "Rename all the videos inside F:\Videos\Movies" now goes into every
  folder (and the folders inside those) and names each movie's file after its folder: The Matrix\the.matrix.1999.1080p.mkv
  becomes The Matrix\The Matrix.mkv. Subtitles follow, films in parts become "- Part 1", a folder holding several films
  gives each its own cleaned name, and videos loose in the top folder get their cleaned title. Samples, trailers, extras
  and TV season folders are left alone. One "Allow this?" with the whole list, and "undo that" puts every name back.
- No more "Hold on: I hadn't actually done that yet" when she's honestly said she hasn't done it yet.

## 0.12.11 (2026-12-06)

- **Fixes the 0.12.10 update that stopped her opening.** Versions copied over by hand (0.12.6 to 0.12.8) didn't match her
  record of installed files, so the updater thought 10 of them were your own edits and kept the old ones: an old window
  with a new rest of Scarlett, which couldn't find the Tidy media page the update had removed. Copy this version over her
  folder by hand once (settings, chats and notes aren't in the zip, so they stay).
- **Updates know their own files.** Each version now carries the fingerprints of every file from every released version,
  so a file that matches any of them is never mistaken for your edit. VERSION, README, CHANGELOG and tests are always
  replaced. If you copy a version over by hand, she notices and records the new files.
- **Her self-test checks every file is there.** A part that imports a file that's missing fails the test, so a broken
  update goes back to the old version by itself instead of installing.
- **If her window can't open, she says so.** The reason goes into logs\crash.log and she offers to go back to the version
  before the last update, instead of silently not appearing.

## 0.12.10 (2026-12-06)

- **Seasons can start again at episode 1.** "InuYasha Season 2 runs E28 to E54; make it E01 to E27" now works: she renames
  each season so its first episode is E01 (S02E28 -> S02E01, S02E29 -> S02E02…). If you don't ask, she tells you when a
  season doesn't start at 1. Names can swap safely, and "undo that" puts them all back.
- **Shows numbered through the whole series** (InuYasha 001 to 167) are read properly: 101 is episode 101, not Season 1
  Episode 1. That was why 126 InuYasha files were "already taken". Aladdin's 101, 102… in Season 1 still mean S01E01, S01E02.
- **She can't pretend any more.** Her notes about earlier skills were in a form she could copy, and she did, writing "I've
  renamed them" with a made-up note. She now sees her earlier skills as the real skill calls they were, and anything that
  looks like a copied note is removed from her answer.
- **She stops repeating herself.** Running the same skill with the same settings again in one answer is blocked; she's told
  it already ran and what it said.
- **Find several file types at once.** "*.jpg, *.png, *.nfo, srt" now works (it found nothing before) and says how many of each.
- **Subtitles can be moved out too.** "Move the pictures, .nfo files, metadata folders and the .srt files to F:\Delete":
  subtitles are included when you mention them (they stay otherwise).
- **"Allow this?" is clearer.** The phone now waits 15 minutes for your answer (was 2), and she can tell "you pressed No"
  from "nobody answered".
- No more blank answers: if her brain gives nothing back, she tells you what the skill did, or asks you to try again.

## 0.12.9 (2026-12-06)

- **Just ask her.** The Skills and Tidy media tabs are gone; everything they did, you ask for in the chat. Tidying in chat now
  only sorts and renames unless you ask for more ("…and convert the videos to mp4", "…and recycle the originals",
  "…without genre folders", "…put the library in F:\Library"), and the "Allow this?" box says which.
- **Every add-on checked.** All Python add-ons were installed for Windows + Python 3.12 and used for real (tray, hotkey,
  her picture, QR code, name reader, music tags, PDF/Word, FFmpeg + HEIC, voice, microphone), and every web service the
  fun skills use was checked. Fixed:
  - **Tailscale** couldn't install from the Downloads tab (its Windows app ID was spelled wrong).
  - **Currency converter** now uses the service's new address (the old one only redirected).
  - **Wikipedia** uses Wikipedia's main lookup, which is more dependable.
  - **NASA picture**: when the free shared key is used up (about 30 an hour) she says so, instead of "couldn't reach the internet".
  - **Her voice** add-on is recognised under its new name (piper_tts), so it won't show as missing after Piper's next update.
  - The brain descriptions were out of date (Llama 3.2 isn't her default; Qwen 3 is).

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
