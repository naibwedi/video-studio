"""Finishing look for the v3 edit.

Builds two overlay assets and the FFmpeg filter that finish.py applies to the
assembled picture before the lyrics go on:

- assets/vignette.png: navy edge vignette matching the Seb Tibeb intro
- assets/fx.mp4: full-length screen layer with drifting gold dust in the praise
  sections and a gold star glint across every hard cut between parts
- FILTER: warm-highlight / blue-shadow grade, soft highlight glow, fx layer,
  vignette and fine film grain
"""
from render import *
import numpy as np
from PIL import Image

W, H, FPS = 960, 540, 24  # fx layer is drawn at half size and scaled up
DUST = [(30.14, 101.29), (354.14, 425.19)]
CUTS = [round(shots[i][0], 2) for i in cuts[1:-1]]
GOLD = np.array([1.0, 0.80, 0.50], 'f')


def vignette():
    y, x = np.mgrid[0:1080, 0:1920].astype('f')
    d = np.sqrt(((x - 960) / 960) ** 2 + ((y - 520) / 600) ** 2)
    t = np.clip((d - 0.52) / 0.78, 0, 1)
    a = (t * t * (3 - 2 * t)) * 0.66
    rgba = np.zeros((1080, 1920, 4), 'u1')
    rgba[..., :3] = (6, 13, 38)
    rgba[..., 3] = (a * 255).astype('u1')
    Image.fromarray(rgba, 'RGBA').save('assets/vignette.png')


def sprite(r):
    k = np.arange(-3 * r, 3 * r + 1, dtype='f')
    g = np.exp(-(k[:, None] ** 2 + k[None] ** 2) / (2 * r * r))
    return g


def dust_weight(t):
    w = 0.0
    for a, b in DUST:
        w = max(w, min(1, (t - a) / 2.5, (b - t) / 2.5))
    return max(w, 0)


def fx():
    rng = np.random.default_rng(12)
    n = 110
    px, py = rng.uniform(0, W, n), rng.uniform(0, H, n)
    vy = rng.uniform(4, 14, n) / FPS
    sway, phase = rng.uniform(3, 12, n), rng.uniform(0, 6.28, n)
    size = rng.choice([1, 1, 1.5, 2, 2.5], n)
    bright = rng.uniform(.25, .9, n)
    sprites = {s: sprite(s) for s in set(size)}
    xs = np.arange(W, dtype='f')
    ys = np.arange(H, dtype='f')
    total = fr(D)
    proc = sp.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
                     '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '16', '-pix_fmt', 'yuv420p', 'assets/fx.mp4'],
                    stdin=sp.PIPE)
    black = np.zeros((H, W, 3), 'u1').tobytes()
    for f in range(total):
        t = f / FPS
        w = dust_weight(t)
        glint = [c for c in CUTS if abs(t - c) < 0.55]
        if w <= 0 and not glint:
            proc.stdin.write(black)
            continue
        canvas = np.zeros((H, W), 'f')
        if w > 0:
            yy = (py - vy * f) % H
            xx = (px + sway * np.sin(t * 0.5 + phase)) % W
            tw = bright * (0.65 + 0.35 * np.sin(t * 2.3 + phase * 3)) * w
            for i in range(n):
                s = sprites[size[i]]
                r = s.shape[0] // 2
                x0, y0 = int(xx[i]) - r, int(yy[i]) - r
                if x0 < 0 or y0 < 0 or x0 + s.shape[1] > W or y0 + s.shape[0] > H:
                    continue
                canvas[y0:y0 + s.shape[0], x0:x0 + s.shape[1]] += s * tw[i]
        img = canvas[..., None] * GOLD * 255
        for c in glint:
            p = (t - c) / 0.55          # -1 .. 1 across the cut
            peak = np.exp(-(p * 2.2) ** 2)
            cx = W * (0.5 + 0.42 * p)
            cy = H * 0.36
            streak = np.exp(-((ys[:, None] - cy) / 3.2) ** 2) * np.exp(-((xs[None] - cx) / (W * 0.33)) ** 2)
            vert = np.exp(-((xs[None] - cx) / 3.0) ** 2) * np.exp(-((ys[:, None] - cy) / (H * 0.16)) ** 2)
            glow = np.exp(-(((xs[None] - cx) / 70) ** 2 + ((ys[:, None] - cy) / 70) ** 2))
            wash = 0.16 * peak
            light = (streak * 0.9 + vert * 0.7 + glow * 0.8) * peak + wash
            img += light[..., None] * GOLD * 255
        proc.stdin.write(np.clip(img, 0, 255).astype('u1').tobytes())
    proc.stdin.close()
    assert proc.wait() == 0


# grade -> highlight glow -> fx layer (screen) -> navy vignette -> grain
FILTER = (
    "[0:v]eq=contrast=1.04:saturation=1.04,format=gbrp,"
    "colorbalance=rs=-0.03:gs=-0.005:bs=0.05:rm=0.01:bm=-0.005:rh=0.045:gh=0.02:bh=-0.035,format=gbrp,split[g][h];"
    "[h]lutrgb=r='if(gt(val,205),(val-205)*4,0)':g='if(gt(val,205),(val-205)*4,0)':b='if(gt(val,205),(val-205)*4,0)',"
    "gblur=sigma=22,format=gbrp[hl];"
    "[g][hl]blend=all_mode=screen:all_opacity=0.32,format=gbrp[glow];"
    "[1:v]scale=1920:1080:flags=bicubic,format=gbrp[fx];"
    "[glow][fx]blend=all_mode=screen,format=gbrp[lit];"
    "[lit][2:v]overlay=format=gbrp,format=yuv420p,noise=c0s=5:c0f=t+u[pre];"
    "[4:v]format=rgba,fade=t=in:st=6.5:d=1:alpha=1[lg];"
    "[pre][lg]overlay=format=auto,format=yuv420p[look]"
)

if __name__ == '__main__':
    vignette()
    fx()
    print('cuts', CUTS)
