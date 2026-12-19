# ኦ ዝ መንክር ወዕጹብ · v3

v3 is a copy of zemenkir-christmas-no-clergy with no logo-marked YouTube footage and a finishing look. effects.py makes assets/vignette.png (navy edge vignette like the intro) and assets/fx.mp4 (gold dust in the praise sections and a star glint on each hard cut) and holds the FFmpeg FILTER. finish.py joins the parts into build/base.mp4, applies the grade, glow, fx layer, vignette and grain, then adds the lyrics. Run effects.py before finish.py after any timing change. The HyperFrames index.html shows the vignette and fx layer and a CSS approximation of the grade, without grain or glow.

Earlier editions stay in projects/zemenkir-christmas-no-clergy and projects/zemenkir-christmas-devotional with their exports.

## No-clergy edition notes

This copy of zemenkir-christmas-devotional removes clergy-centred pictures at 00:47.86, 02:24.04, 05:59.86 and 06:35.36 and upgrades 04:47.73 and 05:33.73 to Google Flow clips. The previous edition stays in projects/zemenkir-christmas-devotional and exports/zemenkir-christmas-devotional for comparison. Original Flow downloads are in flow-source. The Enda Mariam excerpts are assets/endaMurals.mp4 and assets/endaHolyFamily.mp4, cropped from the church tour in exports/zemenkir-christmas-devotional/Handoff-media.

Open [Watch.html](../../exports/zemenkir-christmas-v3/Watch.html) locally to watch the finished videos. Keep the two MP4 files next to the player. The lyric edition has visible text already. For the clean edition, the optional Zemenkir.srt file supplies independently switchable captions in players that support subtitles.

## Editing

- The video-studio dashboard project is zemenkir-christmas-v3. Its project.json contains the shot list and the complete phrase timings. The native dashboard uses its own transitions.
- The HyperFrames project starts at index.html. It uses the same cue list. The bookend title compositions live in compositions/opening and compositions/closing. Their rendered copies are in assets. Use HyperFrames preview for timeline edits. Opening the composition HTML directly does not start a timed player.
- The delivered MP4s use the frame-counted FFmpeg version of the cut, with the supplied Seb Tibeb intro and rendered HyperFrames title cards. The editable previews differ slightly in motion, text metrics and grading. Changes in either visual editor do not automatically update the separate Python build.
- Keep this project under video-studio/projects to preserve the local stock paths. The input is audio/song.wav, the original recording with 2 dB of headroom added.
- Attribution and review items are in asset-credits.md. Review the lyric transcription with a fluent singer and check permissions for the music, prior graphics and local stock before publishing.

## Rebuilding the scripted edit

Use an environment with the video-studio Python packages and FFmpeg and FFprobe on PATH. Start in this folder. Save any manual editor changes separately before rebuilding because these scripts regenerate their respective files.

1. The supplied lyrics are in lyrics.txt. edit.py holds cue times, repeats, shot IDs and trims. Running it writes project.json and Zemenkir.srt.
2. titles.py generates the two HyperFrames title projects. Render each at 24 fps to assets/opening.mp4 and assets/closing.mp4 if the title artwork changes.
3. render.py prepares the stills and builds the numbered video parts in build. It skips existing finished parts. Move changed parts to a backup folder before rebuilding. For timing or shot order changes, back up all part MP4s and rebuild them together.
4. finish.py writes the clean and captioned H.264 masters and styled ASS file. timeline.py writes the editable HyperFrames assembly. review.py creates the viewing page and thumbnail. credits.py creates the credit sheet. Copy the updated SRT and ASS into the export folder after timing changes.
5. verify.py checks both soundtracks and exports review sheets.

The optional speech.py and align.py scripts depend on the locally cached separated voice and MMS model. Their phrase estimates were adjusted against vocal energy and musical repeats in edit.py. The separated track is never mixed into the finished song.

The downloaded camera sources are in the preceding zemenkir-full-cinematic-v2-church project at build/source. The project uses muted clips from assets. The Flow prompts included with the exports describe two optional insert shots.

The still inputs for the devotional inserts are stored in assets. The linen insert uses devotionalLinenMotion.mp4, an animated crop of devotionalLinen.png. All of the documentary Nativity performances remain in this edit.
