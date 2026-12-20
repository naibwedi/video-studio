# video-studio

A small workshop for making videos from a song: lyric videos, teasers, vertical (9:16) and wide (16:9) versions,
with free stock footage, subtitles, your logo and subscribe pop-ups.

You (or Claude) describe a video in one small file, `projects/<name>/project.json`. The tool builds it.
Change the file, build again. Only the parts you changed are re-rendered.

---

## 0. Setup (first time, or on a new PC)

```
powershell -ExecutionPolicy Bypass -File setup.ps1
```

It makes the Python environment, downloads ffmpeg, creates `.env`, and runs `studio doctor`, which checks everything and says what to fix.
Run `studio doctor` any time something seems off. Tests: `.venv\Scripts\python.exe -m unittest discover tests`.

**Speed:** a first full build takes about 5 minutes, and a rebuild after changing one shot about 3 (use `--preview`, about 1 minute, while experimenting).
If `studio doctor` says GPU encoding is off, update your NVIDIA driver to version 610 or newer; builds then use the graphics card and get faster.

## The editor (`studio ui`, or double-click `dashboard.bat`)

A real timeline editor in your browser, opening your actual video. Only this PC can open it.
The first launch builds it (needs Node.js 20+, one minute); after that it starts at once.

```
+--------+------------------------+-----------+
| Media  |   live preview         | Inspector |
| (clips)|   (plays your clips,   | (selected |
|        |    lyrics, cards)      |  item)    |
|        |  |<  <  PLAY  >  >|    | Claude    |
+--------+------------------------+-----------+
|  ruler   0:00      0:30      1:00      1:30   |
|  VIDEO   [shot][shot][shot][shot]...          |
|  LYRICS  [line][line][line]...                |
|  CARDS   [title]   [subscribe]   [end card]   |
|  LOGO    [corner logo ------------]           |
|  MUSIC   waveform                             |
+-----------------------------------------------+
```

- **Live preview:** plays the real clips with the slow drift, grade, cross-fades, Ge'ez subtitles, logo, title card, end card and the
  subscribe pop-up, in 16:9 or 9:16. It is close to the final render, not pixel-identical.
- **Edit on the timeline:** drag the edge of a shot to move a cut (it snaps to the playhead, lyric lines and other cuts), drag the gold
  lyric blocks to retime them, drag a clip from **Media** onto a shot to replace it, cut with **S** or the razor tool, delete with
  **Delete**, zoom with **Ctrl + wheel**. **Ctrl+Z / Ctrl+Y** undo and redo anything; Save turns off again when you undo back to the saved state.
- **Inspector:** click anything to edit its numbers and words. With nothing selected it shows the project: title, theme, channel, paste lyrics, add cards and pop-ups.
- **Render menu:** quick preview, full build, silent video for CapCut, teaser, thumbnails, quality check, CapCut pack. Progress shows next to it;
  click it to see jobs, cancel one, open the folder, or play the latest files.
- **Claude co-editor:** chat with Claude beside the timeline (see below).
- Shortcuts: press **?** in the editor.

### Exact lyric timing (Auto-time lyrics)

Paste your lyrics, then in the Inspector (nothing selected) press **Auto-time lyrics**, or run `studio align <project>` (add `--dry` to only look).
It separates the voice from the music (demucs), lets a speech model (Meta's MMS aligner, with the Tigrinya text transliterated by uroman) find where each
lyric line is sung, then snaps each line's edges to the nearest real breath. A song of two minutes takes about three minutes on the CPU (it runs as a
background job); the editor updates by itself and **Ctrl+Z undoes it**. The voice is cached, so the next run is faster.
On Gundi it agreed with the earlier draft times to within half a second on every line. Always check a few lines by ear (click a lyric block, press play).
`clarity` in the report says how sure it is; chanting or humming that is not in your lyrics is ignored.

One-time install (large: about 2-3 GB with the models, downloaded on first use):
```
.venv\Scripts\python.exe -m pip install -r requirements-ai.txt
```
`studio doctor` tells you whether it is installed. Claude can start it too (the `auto_time_lyrics` tool).

### Make it look good (v0.7)

**Lyrics look.** Select nothing, then in the Inspector open *Lyrics look*: five presets (Classic, Gold karaoke, Bright karaoke, Soft, Bold centre), your own colours,
size, outline and position (bottom, middle, top). **Karaoke** fills each word with the "sung" colour while it is sung. The word times are spread over the line by
word length (a Ge'ez letter is one syllable), so run *Auto-time lyrics* first for the best result. The preview and the render use the same numbers.

**Shots.** Drag a shot sideways on the timeline to put it somewhere else, or use *Earlier / Later* in the Inspector. Every shot keeps its own length, so the video does
not get longer or shorter. Each cut can have its own transition (soft fade, dissolve, dip to black, wipes, slides, circle open, zoom in): select the shot, *Cut into this shot*.

**Beat grid.** The wave-shaped button in the timeline bar finds the tempo and every beat of the song (no extra install). Beats are small ticks, bar starts are tall gold ticks,
and drags snap to them. *Snap cuts to beat* moves every cut onto the nearest beat; *Cut long shots on bars* splits shots longer than 5 seconds on the music.
In the terminal: `studio beats gundi`.

**Smart 9:16 crop.** *Smart 9:16 crop for all shots* (Inspector) looks at every shot and moves the vertical crop toward what stands out in the picture. It stays near the middle
when nothing stands out (landscapes, textures). Check the result with the 9:16 preview and fix single shots with the crop slider. Terminal: `studio crop gundi`.

**Search footage by meaning.** The sparkle button next to the Media search box turns a sentence ("a single candle in a dark room") into matching clips, even where the tags
have no such word. It needs the optional AI install (below); the first use downloads a small model (about 350 MB) and indexes the library (a minute or two).
Claude has the same search (`search_by_meaning`). Terminal: `studio index`.

**Never lose work.** The editor saves 4 seconds after your last change (untick *autosave* in the top bar to stop it). Every save is also kept as a **version** (clock button):
the 40 newest, plus one made just before each Claude request, so a whole Claude turn can be rolled back. *Save as template* keeps a video's look (lyrics style, logo, cards,
pop-ups, grade) so *New video* can start from it. The **Videos** button shows all your videos as cards.

**Publish-ready.** *Render > Export everything* builds both sizes with sound, the CapCut set (silent video, MP3, SRT), thumbnails and the YouTube text in one go.
*YouTube title, description, tags* writes `exports/<video>/YouTube/youtube.txt` (lyrics with times included). It is a draft to paste, nothing is uploaded.

### Any screen, full screen, second monitor (v0.8)

**Resize.** Drag the thin bars between the panels (Media, preview, Inspector, Claude, timeline). Sizes are remembered; *View > Reset panel sizes* starts over. **The layout follows the window:** wide (over 1280 px) shows all panels; medium (800-1280 px) shows the preview and the timeline with one tabbed drawer
(Media, Inspector, Claude) on the right; narrow (a phone or a small window) shows the preview on top and one tab at a time below (Timeline, Media, Inspector, Claude).

**Full screen.** `F` makes the preview fill the screen (or double-click the picture; the controls appear when you move the mouse; Esc leaves). `Shift+F` makes the whole editor full screen.
`Z` is **focus mode**: the side panels fold away so only the preview and the timeline remain. All of these are also in the *View* menu.

**Second monitor.** The button next to full screen (or *View > Preview in its own window*) opens the preview in its own browser window. Drag it to the other screen. It follows the
main window (project, time, play, 16:9 / 9:16) and its play, seek and aspect buttons control the main window. The sound still comes from the main window. Allow pop-ups for the page if the browser blocks it.

### Creative effects (v0.9)

Pick a shot, then *Colour look* (warm gold, night blue, faded film, black and white, deep contrast, soft dawn) and *Camera move* (push in, pull out, drift left or right, rise, hold still).
For the whole video, the *Effects* section of the Inspector has **glow** (soft bloom), **beat pulse** (a faint light pulse on each bar), **golden light dust**, and **light flashes** (put the playhead
on a big moment and press *Light flash at playhead*). The lyrics can also **glow** and **grow in**. Effects appear in the render (Render > Quick preview), not in the editor's live preview.
Claude can use all of this (`set_look`, `set_move`, `set_fx`, `set_text_style`).

### Claude, your co-editor

The panel on the right is Claude working **inside** your edit. Ask in plain words, with the playhead where you mean:

> "Look at the frame under the playhead and find a better shot." · "Make the cuts in the first verse faster." · "Write a title card and an end card." · "Review the pacing of the whole video."

Claude can **read** the edit, **look at frames** (a frame or a grid of frames, shown in the chat), **search your footage** by what it shows, and **change**
shots, cuts, clips, lyric lines and times, the title and end cards, pop-ups and the logo, draft a whole new shot list, and start a render.
While Claude works the timeline is locked ("Claude is editing…") and updates live. **One Ctrl+Z undoes everything Claude did in that turn**;
Ctrl+Y brings it back. It can only use these editing tools: not your files, not the shell, nothing else on this PC.

**One-time sign-in.** The chat runs Claude Code (installed with the Claude desktop app) as a program on your PC.
The desktop app signs itself in, but this copy needs its own login once: the panel shows the command; paste it in PowerShell and finish in the browser.
Prefer an API key? Put `ANTHROPIC_API_KEY=...` in the studio's `.env` (billed per use). Anthropic's rules for using a subscription outside its own apps
have changed several times, so for anything shared with other people use an API key. `studio doctor` shows the status.

**Where Claude Code lives:** the Claude desktop app is a Microsoft Store app, so its files show at `%APPDATA%\Claude` only to the app's own programs.
Your terminal and this studio find it in the real package folder (`%LOCALAPPDATA%\Packages\Claude_...\LocalCache\Roaming\Claude\claude-code`). The sign-in command in the panel already uses that path.

**Use these tools from any Claude** (for example Claude Code in a terminal): `studio mcp-config` prints the settings, or run
`claude mcp add studio -- "<python>" "<studio.py>" mcp`. The tools: `get_project`, `look`, `contact_sheet`, `search_clips`, `check_project`,
`split_shot`, `delete_shot`, `move_cut`, `swap_clip`, `set_shot`, `set_line`, `add_line`, `delete_line`, `shift_lines`, `set_title`, `set_theme`,
`set_card`, `add_popup`, `remove_popup`, `set_logo`, `draft_shots`, `render`. Indices are 1-based, as the editor shows them.

The earlier form-based dashboard is still available at `http://127.0.0.1:8765/classic` (and the link "Classic" in the top bar).
The editor's source is in `editor/` (React + TypeScript + Vite). After changing it: `cd editor`, then `npm run build`
(or `npm run dev` for live reloading while `studio ui` is running).

## The classic dashboard (`/classic`)

A control room in your browser. Double-click **`dashboard.bat`** (or run `studio ui`); it opens `http://127.0.0.1:8765`.
Only this PC can open it, and it stops when you close the window.

| Tab | What you do there |
|---|---|
| **Videos** | See every video; start a new one by choosing a song. |
| **Shots** | A waveform of the song with your lyric lines (gold) and shots (colours). Draft a shot list, drag a picture to move a clip to another slot, swap clips from the library, cut a shot at the playhead. |
| **Lyrics** | Paste the lyrics, then **tap-sync**: play the song and press **T** when each line starts. Or drag the gold blocks on the waveform, or type the seconds. Import an .srt, shift all lines. |
| **Style & cards** | Title, channel name and handle, corner logo timing, the title card, the end card, and the subscribe pop-ups (words and timing). |
| **Clip library** | Search all clips by tag, watch one, edit its tags (this is what makes the draft pick better). |
| **Render** | Build previews or full videos, teaser, thumbnails, quality check, CapCut pack. Jobs run one at a time with a progress bar and a Cancel button. |
| **Files** | Play or download everything that was built; open the folder. |
| **System** | The setup check and the shortcuts. |

Shortcuts: **Space** play/pause, **Left/Right** jump, **T** tap, **E** end of the last tapped line, **[ ]** set the selected line's start/end,
**Ctrl+Z / Ctrl+Y** undo/redo, **Ctrl+S** save. Every save keeps the previous version as `project.json.bak`.

Built with [wavesurfer.js](https://wavesurfer.xyz) (waveform and draggable regions), [SortableJS](https://sortablejs.github.io/Sortable/) (drag to reorder)
and [Lucide](https://lucide.dev) (icons). They are stored in `core/ui/vendor`, so the dashboard works offline. See `THIRD_PARTY.md`.

## 1. Running it

Open a terminal in this folder and use `studio` (a short name for `python studio.py`):

```
studio list                              what projects exist
studio build gundi --preview             fast small draft (about 1 minute)
studio build gundi                       full quality, both 16:9 and 9:16
studio build gundi --size 9x16           only vertical
studio build gundi --variant video_only  no sound, no subtitles (for CapCut)
studio pack gundi                        CapCut set: silent video + MP3 + subtitles
studio check exports\gundi\gundi_16x9.mp4   test a video for damage
```

Finished videos go to `exports\<project>\`.

> The first full build of a video is slow (5-8 minutes) because every shot is rendered once.
> After that, changing one shot takes about a minute: unchanged shots are reused from `.cache\`.
> Always use `--preview` while experimenting.

## 2. The folders

```
projects\gundi\project.json   the whole video: song, lyrics, shots, overlays   <- you edit this
projects\gundi\audio\         the song
library\stock\                downloaded stock clips (named p<id>.mp4)
library\brand\logo.jpg        your channel logo
library\overlays\             subscribe pop-up animations (from Remotion)
exports\                      finished videos, contact sheets
core\                         the program (you do not need to open this)
tools\bin\ffmpeg.exe          the video engine
```

## 3. project.json in plain words

```json
{
  "title": "ጉንዲ ዓይነይ'ዩ",
  "audio": "audio/gundi_full.wav",
  "sizes": ["16x9", "9x16"],
  "subtitles": { "lines": [ { "text": "first line", "start": 17.0, "end": 23.4 } ] },
  "overlays": {
    "logo":       { "image": "library/brand/logo.jpg", "in": 9.5, "out": 104 },
    "title_card": { "text": "Title", "subtitle": "Channel name", "in": 2, "out": 12 },
    "end_card":   { "title": "Title", "handle": "@channel", "tagline": "SUBSCRIBE", "in": 106.5 },
    "popups": [49, 99]
  },
  "shots": [ { "at": 0, "clip": "6960054", "start": 3 },
             { "at": "L3m", "clip": "19120716", "start": 1, "pan": 0.6 } ]
}
```

- **shots**: each one starts at `at` and runs until the next shot. `clip` is a Pexels number (from `library\stock`)
  or the path to your own video or photo. `start` is where in the clip to begin (seconds).
  `pan` (0 to 1) matters only for 9:16: it chooses which part of the wide picture stays in the tall frame.
- **at** can be seconds (`17.0`) or tied to the lyrics: `L3` = start of line 3, `L3m` = middle of line 3.
  Tied times follow the lyrics automatically when you fix the subtitle timing.
- Photos work too: use a `.jpg`/`.png` path as `clip` and it gets a slow zoom.
- Leave out `title_card`, `end_card` or `popups` if you do not want them.

Quick edits without opening the file:

```
studio shots gundi                              list shots with their times
studio swap gundi --at 17 --clip 6988904        change the clip of the shot at 17 s
studio swap gundi --at L3m --clip 19120716 --start 1
```

## 4. Exact subtitle timing (tap-sync)

The subtitle times Claude gets from the computer are a draft. To make them exact:

1. `studio tap gundi` makes a page: `projects\gundi\build\tap_sync.html`. Open it in your browser.
2. Press Play (it runs slowed down) and press **Space** at the moment each line starts being sung. Press **E** if the singing stops before the next line.
3. Press **Download .srt**.
4. `studio import-srt gundi C:\Users\naib\Downloads\gundi_lyrics_tapped.srt`
5. Build again.

## 5. Getting clips

Three ways, easiest first:

**A. Ask Claude (no key, works today).** Tell Claude the theme ("candles, roots, dark water"). Claude searches
Pexels in the browser, downloads the clips into `library\stock`, and shows you a picture sheet to choose from.
(Pexels has paused new API keys, so this is the main route for now.)

**B. By clip number.** If you know a clip number (the digits at the end of a Pexels video address):

```
studio fetch-ids 6988904 855482 --sheet
```

**C. Pixabay search (needs a free key).**

```
studio fetch "tree roots" --count 12 --source pixabay
```

Downloads 12 clips and makes a choosing sheet in `exports\_sheets\`. Pixabay clips are named `pb<number>` (for example `pb12345`)
and are used in project.json the same way as Pexels numbers.

### Pixabay key setup (free, 2 minutes)

1. Go to **https://pixabay.com/api/docs/** and log in (or sign up, free).
2. Once logged in, the documentation page shows your key in the text ("key (required)"). Copy it.
3. In this folder copy `.env.example` and rename the copy to `.env`.
4. Open `.env` in Notepad, replace `PASTE_YOUR_KEY_HERE` with your key, save.
5. Test: `studio fetch "candle flame" --count 6 --source pixabay`.

Keep the key private (only in `.env`, never in chat). Pixabay videos are free to use, no attribution needed.
(If Pexels opens new keys again: put it on the `PEXELS_API_KEY=` line and `studio fetch "..."` will use it.)

## 5b. Make a video fast: draft, thumbnail, teaser, quality check

Every clip in `library\stock` is tagged (what it shows, and whether a person is in it) in `library	ags.json`.

```
studio new myvideo "C:\path	o\song.wav" --title "My Title"   start a project
(put the lyric lines with their times into projects\myvideo\project.json)
studio draft myvideo --theme "repentance candle"               write a first shot list
studio draft myvideo --dry                                     show the plan without writing
studio build myvideo --preview                                 watch a fast draft
studio qc myvideo                                              quality check (see below)
studio thumb myvideo                                           3 YouTube thumbnails (1280x720)
studio teaser myvideo                                          ~50 s teaser from the finished video
```

- **Theme words:** `repentance, sorrow, mourning, prayer, praise, hope, journey, nature, bondage, emptiness, church`, or any tag
  such as `candle`, `chains`, `roots`, `fog`. Give a lyric line its own words with `"keywords": ["chains", "dark"]`.
  Faces are avoided by default (silhouettes and hands are fine); `--people` allows faces. `--seed 2` gives a different pick.
- **Tag new clips:** `studio tag add 123456 "candle dark warm" --people 0` (0 none, 1 silhouette/hands, 2 face). Search: `studio tag find candle church`.
- **`qc`** runs by itself after every build (see "Automatic checks" below); `studio qc myvideo` checks again.
- **Teaser:** the default cut is the start of the first verse, two spots further in, and the end card. Choose your own with
  `--segments "17-31,70-84,110-122"` or `"teaser": {"segments": [[17, 31], [70, 84]]}` in project.json.
- **Thumbnails** are made from the silent video (`--variant video_only`) so no subtitles show; `--at 20,60` picks the moments,
  `--text` and `--sub` change the words.

### Subscribe pop-ups
`"popups": [49, 99]` slides in a card at those seconds, "clicks" SUBSCRIBE, then slides out. For your own words:
`"popups": [{"at": 49, "tagline": "Subscribe for the full mezmur", "dur": 5, "click": 2.6}]`.
The channel name and handle come from `"channel"` in project.json (defaults are set for ሰብአ ሰገል).
`"popup_style": "mov"` brings back the old Remotion video pop-up.

## 6. Starting a new video

```
studio new myvideo "C:\path\to\song.wav" --title "My Title"
```

Then edit `projects\myvideo\project.json`, or just tell Claude:
**the song file, the lyrics (Ge'ez is fine), the mood or theme, and which sizes you want.** Claude fills in the project,
picks and shows you footage to choose from, and builds it.

## 7. What each build makes

| Variant | Sound | Subtitles | Command |
|---|---|---|---|
| full | yes | yes | `--variant full` (default) |
| nosubs | yes | no | `--variant nosubs` |
| video_only | no | no | `--variant video_only` |

`studio pack <project>` collects the silent video, an MP3 and the subtitles in `exports\<project>\CapCut\`.

## 8. If something goes wrong

- **"Stock clip ... is not downloaded"**: run `studio fetch-ids <number>` or `studio fetch-ids <number> (or ask Claude to find clips)`.
- **A render stops with an error**: run the same command again; finished shots are kept.
- **A video looks damaged**: `studio check <file>`. Never run two builds at the same time on the same project.
- **Subtitle letters look wrong**: the font must be installed. The default is Ebrima (comes with Windows 10/11).

## 9. Not included yet (could be added)

- Automatic subtitle timing is a rough draft only; tap-sync is the accurate way.

## Lyric fonts (v0.10)
Pick the font of the lyrics in the editor (Lyrics look > Font). Choices: Ebrima (default), Habesha Serif (Zibriqriq, Distort, Distort Italic), Agbalumo and Bela Bereka. The font files are in `library/fonts` (see the README there for licences); to add another, copy the .ttf there and add one line to `core/fonts.py` and to `FONTS` in `editor/src/model.ts` (use the font's full name, not just its family). `set_text_style` through Claude does not know about fonts yet.

## Your own media and web search (v0.11)

In the editor's **Media** panel: the upload arrow adds your own photos or videos (or drop files on the panel); the globe button searches
Wikimedia Commons for free-to-use photos and videos (no key). Added files get numbers from 9100001 and the tag `mine` or `web`.
Web files that need a credit (CC BY / CC BY-SA) are listed in `library/sources.json`, and `studio youtube` puts the credit line in the description.

## Brand kit, automatic checks and layouts (v0.12)

### Brand kit (`library/brand/brand.json`)

The channel's logo, intro clip, colours, lyric font and the credits roles live in one file. Every project starts from it,
so nothing has to be added afterwards. A project overrides any part in its own project.json, or ignores the kit with `"brand": false`.

- **Corner logo:** from the kit (fades in at 6.5 s, stays to the end) unless the project sets its own `overlays.logo`.
- **Intro:** `"intro": true` plays `library/brand/intro.mp4` (the seb tibeb logo animation, 6.5 s) over the start and fades into the video.
- **Credits bar:** `"credits": true` uses the kit's roles; usually you set the names per song:
  `"credits": {"items": [["Singer", "Zemarit ..."], ["Melody & lyrics", "Seb Tibeb production"]]}`. Roles with an empty name are left out.
  It shows in the instrumental opening and ending, where no lyric is on screen; set your own times with `"show": [[9.5, 29], [430, 452]]`.
- `studio new` (and New project in the editor) turns the intro and credits bar on for every new song.

### Automatic checks (`studio qc`)

After every `studio build` the finished file is checked and a report is written next to it as `<video>.qc.html`
(PASS or FAIL, every note, the numbers, and a strip of frames). `--no-qc` skips it. What it checks:

- picture size, frame rate and **frame count** (the video is exactly as long as the song)
- **sound in sync with the song file** (to the millisecond, at three places) and at the same level; decode errors
- **the corner logo is really there** (compares the frames with the logo picture)
- **BT.709 colour tags** (without them some players and YouTube show the colours washed out; builds now always add them)
- black or frozen picture, long silences, loudness and clipping
- in the project: letters the lyric font cannot draw, the credits bar covering a lyric line, lyric/shot/overlay timing

If a player has the old video open, the build no longer fails at the very end: the new file is saved as `name-v2.mp4` and the build says so.

### Layouts: a whole-video design instead of shots

`"layout": {"kind": "lyric-panel", ...}` in project.json renders the video from **one painting** with the lyrics in a panel beside it
(the design of the zemenkir-christmas-lyric edition): a slow 2.5D camera from a depth map, lantern and star light, sky stars, mist,
gold dust in praise sections, animated gold/cream lyrics, an opening and closing title card, a gold visualizer, then the brand intro,
grade, glow, navy vignette, credits bar, logo and grain. All settings are described at the top of `core/layouts/lyric_panel.py`;
`projects/zemenkir-christmas-lyric/project.json` is a full example. The smallest version:

```json
"layout": {"kind": "lyric-panel", "background": "assets/painting.png", "accent": ["ሃሌ ሉያ"], "subtitle": "ልደት · CHRISTMAS MEZMUR"}
```

- The depth map is made automatically the first time (Depth Anything V2 Small, CPU, about a minute) and kept in `build/`.
- Lyrics, timing, title, credits and logo come from the normal project fields, so the editor and Auto-time lyrics work as usual.
- `studio build <project> --from 25 --to 60` renders just that part at full quality to check a look; `--preview` renders 40 s around the first lyric.
- The picture and the text are drawn as two separate layers. Change a lyric, its timing or the title and only the text layer is redrawn
  (a 20 s part: about 1.5 min instead of 3.5); change the credits, logo or intro and only the finish runs.
- `studio build <project> --size 9x16` makes a **Short**: the painting on top, title, lyrics, visualizer and "singer · handle" below,
  30-60 s around the chorus (the part with the most accent lines). Set `"layout": {"short": {"focus": 0.22, "from": 46, "to": 102}}`
  to move the crop (0 = left of the painting, 1 = right) or pick the part yourself.
- In the editor, a paused frame of a layout video shows the **real look** (last saved version, before the final grade).

## v0.13: look, Shorts, YouTube pack, archive, clips template

- **Brand look** (`"look"` in `library/brand/brand.json`): every video gets the warm grade, a soft glow on the highlights, a navy
  edge vignette and fine grain unless the project sets its own `grade`.
- **YouTube pack** (`studio youtube <project> [--at 15]`): `exports/<project>/YouTube/` with the description (title, chapters,
  credits, lyrics), `chapters.txt`, captions `.srt` and `thumbnail.jpg`. Chapters come from `"chapters": [[0, "title"], [30, "ሃሌ ሉያ"]]`
  in project.json, or are found from the pauses in the singing.
- **Archive** (`studio archive <project>`, `studio archive <project> --restore`, or the box icon on a video in *All your videos*):
  moves a project to `archive/` (not in git) so the list stays short. Nothing is deleted.
- **Nudge** (Inspector, on a lyric line): move the line, or the line and every later one, by ±0.05/0.1/0.5 s.
- **Clips story template** (`library/templates/clips-story.json`, from the zemenkir v3 edit): the **Prayer** lyric look
  (large Bela Bereka cream lyrics on a dark veil with a gold rule and cross, lines with the title's first words in gold),
  a gold star glint at each sung section (`"fx": {"glints": "sections"}` or a list of times), gold dust
  (`"dust": true` or only in windows `[[30, 60]]`), the brand intro and credits. Apply it from *Earlier versions and templates*.
