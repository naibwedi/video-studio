# ኦ ዝ መንክር ወዕጹብ · single-background lyric edition

One painted Nativity, brought to life, carries the whole 7:35 mezmur. The audio and the 88 Tigrinya cues are the same as in the other Zemenkir editions.

## Pipeline

1. `depth.py` estimates a depth map for `flow-source/bgA.jpg` (Depth Anything V2 Small) and writes `assets/bg.png` and `assets/depth.png`.
2. `lyric.py stills 31 40.5 ...` renders review frames to `build/stills/`.
3. `lyric.py render` renders the scene in four parallel segments and joins them into `build/scene.mp4`. It also caches the visualizer bands in `build/bands.npy`.
4. `finish.py` adds the Seb Tibeb intro, grade, highlight glow, vignette, credits bar, logo, film grain and the song. It writes `exports/zemenkir-christmas-lyric/`.

Edit `credits.json` and run `finish.py` again to change the credits; the scene does not need re-rendering.

## What moves

- A 2.5D parallax camera, driven by the depth map, makes slow drifts and pushes. It pushes a little deeper in the two ሃሌ ሉያ praise sections.
- Flickering lantern light, a twinkling Bethlehem star with pulsing rays, twinkling sky stars, and mist drifting over the far hills.
- Warm dust floats in the lantern light. Gold dust falls in the praise sections.
- Lyrics: the words of each line rise in one after another from a soft blur, a light sweep crosses the line, and the line lifts away on exit. The ኦ ዝ መንክር refrain is gold with a star glint.
- A gold mirrored visualizer under the lyrics follows the song.
- The opening and closing title cards have a drawn gold rule and the channel name. The credits bar shows under both cards.

The background was made with Google Flow (Nano Banana 3); the prompt is in `Credits.md`.

## Now built by the studio

This edition is described entirely in `project.json` ("layout": lyric-panel, intro, credits, logo), so `studio build zemenkir-christmas-lyric`
makes it (`--from 25 --to 60` for a quick part). The frames are pixel-identical to the first release made with `lyric.py` + `finish.py`,
which are kept here for reference only.
