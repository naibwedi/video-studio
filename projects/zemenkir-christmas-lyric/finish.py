"""Overlay (credits bar + logo), brand intro, grade, glow, vignette, grain and audio.
Reads build/scene.mp4 from lyric.py and writes the export."""
import json, subprocess, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FFMPEG = '../../tools/bin/ffmpeg.exe'
W, H, FPS, D = 1920, 1080, 24, 455.4
N = round(D * FPS)
out = Path('../../exports/zemenkir-christmas-lyric'); out.mkdir(parents=True, exist_ok=True)

def overlays():
    cr = json.load(open('credits.json', encoding='utf8'))['credits']
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    band = np.zeros((H, W, 4), np.uint8)
    y = np.arange(H)[:, None]
    a = np.clip((y - 930) / 150, 0, 1) ** 1.5 * 175
    band[..., 0], band[..., 1], band[..., 2], band[..., 3] = 6, 12, 30, a.astype(np.uint8)
    im = Image.alpha_composite(im, Image.fromarray(band, 'RGBA'))
    d = ImageDraw.Draw(im)
    role = ImageFont.truetype('C:/Windows/Fonts/georgiai.ttf', 22)
    name = ImageFont.truetype('C:/Windows/Fonts/georgia.ttf', 28)
    n = len(cr)
    for k, (r, v) in enumerate(cr):
        x = W * (k + 0.5) / n
        d.text((x, 1012), r, font=role, fill=(240, 196, 118, 255), anchor='mm')
        d.text((x, 1046), v, font=name, fill=(250, 242, 222, 255), anchor='mm')
        if k:
            xs = W * k / n
            d.line([(xs, 1006), (xs, 1052)], fill=(240, 196, 118, 90), width=1)
    im.save('build/credits.png')
    logo = Image.open('assets/logo.png').convert('RGBA').resize((118, 118), Image.LANCZOS)
    lg = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    la = np.array(logo); la[..., 3] = (la[..., 3] * 0.88).astype(np.uint8)
    lg.alpha_composite(Image.fromarray(la), (W - 118 - 42, 34))
    lg.save('build/logo.png')

FILTER = (
    "[1:v]scale=1920:1080,fps=24,format=yuva420p,fade=t=out:st=5.6:d=0.9:alpha=1[intro];"
    "[0:v][intro]overlay=eof_action=pass,eq=contrast=1.03:saturation=1.03,format=gbrp,"
    "colorbalance=rs=-0.02:gs=-0.005:bs=0.04:rm=0.01:bm=-0.005:rh=0.035:gh=0.015:bh=-0.03,format=gbrp,split[g][h];"
    "[h]lutrgb=r='if(gt(val,210),(val-210)*4,0)':g='if(gt(val,210),(val-210)*4,0)':b='if(gt(val,210),(val-210)*4,0)',"
    "gblur=sigma=22,format=gbrp[hl];"
    "[g][hl]blend=all_mode=screen:all_opacity=0.24,format=gbrp[glow];"
    "[glow][2:v]overlay=format=gbrp[vig];"
    "[3:v]format=rgba,split[c1][c2];"
    "[c1]fade=t=in:st=9.5:d=1.5:alpha=1,fade=t=out:st=28.2:d=1.2:alpha=1[ca];"
    "[c2]fade=t=in:st=429:d=1.5:alpha=1,fade=t=out:st=451.4:d=1.5:alpha=1[cb];"
    "[4:v]format=rgba,fade=t=in:st=8:d=2:alpha=1[lg];"
    "[vig][ca]overlay=format=gbrp[v1];[v1][cb]overlay=format=gbrp[v2];[v2][lg]overlay=format=gbrp,"
    "format=yuv420p,noise=c0s=5:c0f=t+u,fade=t=out:st=453.6:d=1.8[look]"
)

if __name__ == '__main__':
    overlays()
    dst = out / 'Zemenkir-lyric-1080p.mp4'
    subprocess.check_call([FFMPEG, '-v', 'error', '-stats', '-y', '-i', 'build/scene.mp4', '-i', 'assets/brandIntro.mp4',
        '-loop', '1', '-framerate', '24', '-i', 'assets/vignette.png',
        '-loop', '1', '-framerate', '24', '-i', 'build/credits.png',
        '-loop', '1', '-framerate', '24', '-i', 'build/logo.png',
        '-i', 'audio/song.wav', '-filter_complex', FILTER, '-map', '[look]', '-map', '5:a', '-frames:v', str(N),
        '-c:v', 'libx264', '-threads', '8', '-preset', 'slow', '-crf', '15', '-pix_fmt', 'yuv420p',
        '-colorspace', 'bt709', '-color_trc', 'bt709', '-color_primaries', 'bt709',
        '-c:a', 'aac', '-b:a', '320k', '-movflags', '+faststart', str(dst)])
    for f in ('Zemenkir.srt', 'Zemenkir.ass'):
        (out / f).write_bytes(Path(f).read_bytes())
    print('finish done', dst)
