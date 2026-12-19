from edit import *
from urllib.parse import quote
out=Path('../../exports/zemenkir-christmas-v3')
s="""# ኦ ዝ መንክር ወዕጹብ
## Production and source notes

The recording and Tigrinya lyrics were supplied for this project. The opening animation is the supplied Seb Tibeb logo intro. Its source audio is muted and the mezmur starts at the first frame. The local Nativity and Magi images and Bethlehem sequences are from the earlier Zemenkir edits. The three Bethlehem and Magi inserts are existing video files from the owner's Downloads folder. The devotional edition added six images made with the built-in image generator. This no-clergy edition adds four motion clips made in Google Flow (Omni 1.2 Flash, 10 seconds, 720p upscaled to 1080p in Flow), each animated from one of those generated images as its first frame. The local library does not identify the creator or publication license of the earlier works.

The Asmara churches, Debre Bizen and St. Luke are photographs or reproductions from Eritrea. The historic Ethiopian works are credited by collection below. The Christmas service and separate Nativity performances are used as documentary and devotional inserts over the supplied mezmur. All source-video audio is muted.

## Changes in v3

v3 builds on the no-clergy edition. It removes every downloaded clip that carried a channel logo (the Abu Dhabi choir and the Ldetna children, ten shots in all) and adds a finishing look across the whole film: a navy edge vignette matching the Seb Tibeb intro, a warm-highlight and blue-shadow grade, a soft glow on highlights, fine film grain, drifting gold dust in the two ሃሌ ሉያ praise sections, and a gold star glint across each of the 13 hard cuts.

- 00:54.20 · Flow, candles in worshippers' hands
- 01:11.36 · Asmara Christmas service, source from 01:26.5
- 01:29.70 · Enda Mariam mural of the Flight into Egypt
- 03:14.64 · Flow, kebero and begena by lamplight
- 03:37.24 · Flow, worshippers in netela entering a highland church
- 05:03.97 · Asmara Christmas service, source from 00:47.5
- 05:23.67 · Asmara Christmas service, source from 00:20
- 05:38.36 · Flow, stars over the Eritrean highlands
- 06:18.20 · Enda Mariam gate towers
- 06:41.63 · Flow, illuminated Ge'ez manuscript by candlelight

## Changes in the no-clergy edition

This edition removes clergy-centred pictures. Choir members and the distant congregation remain.

- 00:47.86 · The 1909 photograph of clergy at Enda Mariam is replaced by Enda Mariam interior murals.
- 02:24.04 · Abune Petros's televised benediction is replaced by the Flow Nativity panel shot.
- 05:59.86 · The Wikimedia photograph of Ethiopian Orthodox priests at the altar is replaced by the Holy Family mural at Enda Mariam.
- 06:35.36 · The televised patriarch blessing is replaced by the Flow Bethlehem shot.
- 04:47.73 and 05:33.73 · The gifts still and the locally animated linen clip are upgraded to Flow motion clips.

## V2 sources

- [Enda Mariam Cathedral in Asmara](https://commons.wikimedia.org/wiki/File:Asmara%2C_cattedrale_ortodossa_04.JPG) · Sailko · [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/).
- [Adoration of the Magi in an eighteenth-century manuscript, Yeha, Ethiopia](https://commons.wikimedia.org/wiki/File:Yeha%2C_chiesa_di_abuna_aftse%2C_museo%2C_manoscritto_del_xviii_secolo_00_adorazione_dei_magi.jpg) · Photo by Sailko · [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).

## Devotional inserts

- 01:56 · Bethlehem before dawn, under the verse about God coming to earth.
- 02:11 · A painting of the newborn Christ accompanies the line about his human age.
- 03:02 · An illustration of the four living creatures follows the Eritrean icon of St. Luke.
- 03:53 · Shepherds outside Bethlehem accompany the line about God appearing among creation.
- 04:48 · Gold, frankincense and myrrh follow the Yeha manuscript's Adoration of the Magi. Flow motion clip from the generated still.
- 05:34 · Linen in the manger accompanies the line about Christ taking our flesh. Flow motion clip from the generated still, used from 2.8 seconds in.

## Google Flow inserts

Generated in Google Flow with Omni 1.2 Flash, Frames mode, each from the named generated still as its first frame. Clip audio is muted.

- 02:24 · Nativity panel by lamplight · first frame devotionalNewborn.jpg.
- 04:48 · Gifts of the Magi · first frame devotionalGifts.jpg.
- 05:34 · Linen in the manger · first frame devotionalLinen.png.
- 06:35 · Bethlehem at blue hour · first frame devotionalBethlehem.jpg.
- 00:54, 03:14, 03:37, 05:38, 06:41 · Five v3 text-to-video shots (candles, kebero and begena, church doorway, highland stars, Ge'ez manuscript), downloaded at 720p and upscaled in the edit.

The [generation prompts](Generated-inserts.md) record the exact image and Flow prompts.

## Christmas footage

- [Ledet at Enda Mariam, Asmara, January 7, 2025](https://www.youtube.com/watch?v=VefrzMfkJFA) · Hay que caminar. Source ranges start near 00:20, 00:40, 00:47, 00:54, 01:06, 01:18, 01:26 and 01:39.
- [Orthodox Tewahedo Church (Enda Mariam) in Asmara, Eritrea](https://www.youtube.com/watch?v=_K8vO7z7ao4) · እኔ እና ቤቴ me and my house. Church tour. Two muted excerpts of the interior murals, cropped to keep the uploader's mark outside the picture: source 18:01–18:09 at 00:47.86, the Flight into Egypt frieze from source 19:29.5 at 01:29.70, the Holy Family panel at source 25:49–25:56 at 05:59.86, and the gate towers from source 26:53 at 06:18.20.

Removed in v3 because of channel logos: the Kidane Mehret choir, Abu Dhabi (PevEc3ryFCs) and the Ldetna children (1fsZU21GWvQ). Removed in the no-clergy edition: the ERI-TV benedictions by Abune Petros (vQ-iRu2U85c) and the Patriarch (KgJZwqetQ8g), the 1909 Enda Mariam clergy photograph, and the Wikimedia photograph Ethio-orthodox-priests.jpg.

## Artwork and photographs

The visual adaptations use framing, cropping, zooming, dissolves and text overlays. Adaptations of CC BY-SA images are offered under the same linked license as each source. Retain credits and review the applicable sharing terms when preparing a public release.

"""
links={}
for f in Path('build').glob('links*.json'):links.update(json.loads(f.read_text(encoding='utf-8-sig')))
def add(name,page,by,lic):
 global s
 url={'CC0':'https://creativecommons.org/publicdomain/zero/1.0/','Public domain':'https://creativecommons.org/publicdomain/mark/1.0/'}.get(lic)
 if not url:url='https://creativecommons.org/licenses/'+lic.lower().replace('cc ','').replace(' ','/')+'/'
 s+=f'- [{name}]({page}) — {by} · [{lic}]({url})\n'
for k,by,lic in [('luke','T95Tank','CC0'),('asmara','Sailko','CC BY-SA 3.0'),('enda','David Stanley','CC BY 2.0'),('michael','Clay Gilliland','CC BY-SA 2.0'),('bizen','Grullab','CC BY-SA 4.0'),('angels','A. Davey','CC BY 2.0'),('book','Unknown Amhara scribes, Metropolitan Museum of Art','Public domain'),('annunciation','Walters Art Museum Illuminated Manuscripts','CC0'),('milk','Ethiopian Orthodox','CC0'),('throne','Google Art Project reproduction','Public domain')]+[('panel'+i,'Walters Art Museum, Ethiopian collection','CC BY-SA 3.0') for i in ('3612','364','366','367')]:
 f=links[k];add(f[5:].replace('_',' '),'https://commons.wikimedia.org/wiki/'+quote(f,safe=':,'),by,lic)
lib=json.loads(Path('../../library/sources.json').read_text(encoding='utf8'))
for key in ('9000046',):
 v=lib[key];add(v['title'],v['page'],v['author'],v['license'])
s+="""
## Moving images

- [Candles and figures on an Orthodox altar](https://www.pexels.com/video/candles-and-figures-on-orthodox-altar-10620112/) from Pexels. See [Pexels license](https://www.pexels.com/license/).
- The following clips came from the existing video-studio stock collection. Links use the stored numeric identifiers for review. The local index does not establish complete author and licensing details for these clips.
"""
for k in sorted({k for _,k,*_ in shots if type(k)==int and k!=10620112 and not str(k).startswith(('90000','91000'))}):
 s+=f'  - [Stock {k}](https://www.pexels.com/video/{k}/)\n'
s+="""
## Typography and edit

Bela Bereka by Abel Daniel, SIL Open Font License, from the local font library. HyperFrames was used for opening and closing animation and the editable timeline. The delivery render combines those animations with a frame-counted FFmpeg assembly and separately timed ASS lyrics.
"""
(out/'Credits.md').write_text(s,encoding='utf8')
project_credits=s.replace('(Generated-inserts.md)',f'({out.as_posix()}/Generated-inserts.md)')
Path('asset-credits.md').write_text(project_credits,encoding='utf8')
