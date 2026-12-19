"""Single-background lyric edition of ኦ ዝ መንክር ወዕጹብ.

One painted Nativity (assets/bg.png) brought to life:
- 2.5D parallax camera driven by a depth map (depth.py, Depth Anything V2 Small)
- flickering lantern light, twinkling Bethlehem star and sky stars, drifting valley mist
- warm dust in the lantern light, gold dust in the two ሃሌ ሉያ praise sections
- animated lyrics: words rise in from a soft blur, a light sweep crosses each line,
  gold accent and star glint on the ኦ ዝ መንክር refrain, lines lift away on exit
- gold audio visualizer driven by the song

Usage:
  python lyric.py stills 40 95 210 ...   review frames to build/stills/
  python lyric.py render                 full scene in 4 parallel segments -> build/scene.mp4
Credits bar and logo are a separate overlay (overlay.py); finish.py does grade, intro and audio.
"""
import sys, os, re, math, subprocess
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
from scipy.io import wavfile

W, H, FPS = 1920, 1080, 24
D = 455.4
N = round(D * FPS)                      # 10930
SW, SH = 2208, 1242                     # source canvas, 15% larger than the frame
FFMPEG = '../../tools/bin/ffmpeg.exe'
FONT = 'assets/bela-bereka.ttf'
LATIN = 'C:/Windows/Fonts/georgia.ttf'
PANEL_X, PANEL_Y, MAXW = 1440, 470, 820
DUST = [(30.14, 101.29), (354.14, 425.19)]
WORKERS = 4

def smooth(x):
    x = min(max(x, 0.0), 1.0); return x * x * (3 - 2 * x)
def ease(x):
    x = min(max(x, 0.0), 1.0); return 1 - (1 - x) ** 3
def env(t, a, b, r=2.5):
    return smooth((t - a) / r) * smooth((b - t) / r)
def gauss(shape, cx, cy, sx, sy=None):
    sy = sy or sx
    y, x = np.ogrid[:shape[0], :shape[1]]
    return np.exp(-((x - cx) ** 2 / (2 * sx * sx) + (y - cy) ** 2 / (2 * sy * sy))).astype(np.float32)

# ---------------------------------------------------------------- scene setup
class Scene:
    def __init__(self):
        bg = cv2.imread('assets/bg.png')[:, :, ::-1].astype(np.float32) / 255
        self.bg = cv2.resize(bg, (SW, SH), interpolation=cv2.INTER_AREA)
        d = cv2.imread('assets/depth.png', cv2.IMREAD_UNCHANGED).astype(np.float32) / 65535
        d = cv2.GaussianBlur(cv2.resize(d, (SW, SH), interpolation=cv2.INTER_AREA), (0, 0), 5)
        ox, oy = (SW - W) // 2, (SH - H) // 2
        self.rel = d[oy:oy + H, ox:ox + W] - 0.3           # depth relative to the focus plane
        X, Y = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
        self.cx, self.cy = X - W / 2, Y - H / 2
        # light fields in source space (move with the parallax)
        s = SW / 2720
        lx, ly = 372 * s, 440 * s                          # lantern flame
        sx, sy = 1573 * s, 178 * s                         # Bethlehem star
        self.lan_soft = gauss((SH, SW), lx, ly, 240)
        self.lan_core = gauss((SH, SW), lx, ly, 46)
        self.star_halo = gauss((SH, SW), sx, sy, 50)
        self.star_rays = gauss((SH, SW), sx, sy, 210, 2.2) + gauss((SH, SW), sx, sy, 2.2, 160)
        rng = np.random.default_rng(7)
        self.sky = [np.zeros((SH, SW), np.float32) for _ in range(3)]
        n = 0
        while n < 75:
            x, y = rng.uniform(SW * 0.47, SW - 20), rng.uniform(20, SH * 0.5)
            if d[int(y), int(x)] > 0.12 or math.hypot(x - sx, y - sy) < 90: continue
            r = rng.uniform(1.0, 1.9); a = rng.uniform(0.25, 0.75)
            x0, y0 = int(x) - 8, int(y) - 8
            self.sky[n % 3][y0:y0 + 17, x0:x0 + 17] += a * gauss((17, 17), x - x0, y - y0, r)
            n += 1
        # valley mist (output space, tileable horizontally)
        low = rng.standard_normal((90, 240)).astype(np.float32)
        low = cv2.GaussianBlur(np.tile(low, (1, 3)), (0, 0), 4)[:, 240:480]
        low = (low - low.min()) / (low.max() - low.min())
        tex = cv2.resize(low, (2 * W, H), interpolation=cv2.INTER_CUBIC)
        self.fog = np.concatenate([tex, tex], 1)
        yy = np.linspace(0, 1, H, dtype=np.float32)[:, None]
        xx = np.linspace(0, 1, W, dtype=np.float32)[None, :]
        far = np.clip(1 - (self.rel + 0.3 - 0.2) / 0.3, 0, 1)
        self.fogmask = (np.clip((yy - 0.5) / 0.25, 0, 1) * np.clip((xx - 0.38) / 0.2, 0, 1) * far).astype(np.float32)
        # particles
        def parts(n, seed):
            r = np.random.default_rng(seed)
            return dict(x=r.uniform(0, 1, n), y=r.uniform(0, 1, n), ph=r.uniform(0, 6.3, n),
                        f=r.uniform(0.08, 0.3, n), s=r.uniform(0.8, 2.4, n), b=r.uniform(0.25, 0.65, n),
                        vx=r.uniform(-4, 4, n), vy=r.uniform(-14, -5, n))
        self.motes = parts(70, 11)
        self.gold = parts(150, 12)
        self.gold['vy'] = np.random.default_rng(13).uniform(6, 22, 150)
        big = np.random.default_rng(14).uniform(0, 1, 150) < 0.15
        self.gold['s'][big] = np.random.default_rng(15).uniform(4, 7, big.sum())
        self.gold['b'][big] *= 0.35
        self.kern = {}
        # visualizer + lyrics
        self.bands = np.load('build/bands.npy')
        self.lines = load_lines()
        self.cards = make_cards()
        g = np.zeros((121, 121), np.float32)
        g += gauss((121, 121), 60, 60, 55, 1.6) + gauss((121, 121), 60, 60, 1.6, 40) + 1.4 * gauss((121, 121), 60, 60, 5)
        self.glint = g

    def kernel(self, s):
        k = round(s * 2) / 2
        if k not in self.kern:
            r = int(k * 3) + 1
            self.kern[k] = gauss((2 * r + 1, 2 * r + 1), r, r, k)
        return self.kern[k]

    def splat(self, buf, x, y, s, a):
        k = self.kernel(s); r = k.shape[0] // 2
        xi, yi = int(x), int(y)
        x0, y0, x1, y1 = xi - r, yi - r, xi + r + 1, yi + r + 1
        if x1 <= 0 or y1 <= 0 or x0 >= W or y0 >= H: return
        kx0, ky0 = max(0, -x0), max(0, -y0)
        kx1, ky1 = k.shape[1] - max(0, x1 - W), k.shape[0] - max(0, y1 - H)
        buf[max(0, y0):min(H, y1), max(0, x0):min(W, x1)] += a * k[ky0:ky1, kx0:kx1]

    def frame(self, i):
        t = i / FPS
        praise = sum(env(t, a, b, 4) for a, b in DUST)
        # camera
        z = 1.0 + 0.03 * (0.5 - 0.5 * math.cos(2 * math.pi * t / 80)) + 0.015 * praise
        px = math.sin(2 * math.pi * t / 57)
        py = 0.6 * math.sin(2 * math.pi * t / 43 + 1.3)
        zz = 1 + (z - 1) * (1 + 1.2 * self.rel)
        mx = SW / 2 + self.cx / zz - 24 * px * self.rel
        my = SH / 2 + self.cy / zz - 17 * py * self.rel
        img = cv2.remap(self.bg, mx, my, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
        # lights
        fl = 1 + 0.10 * math.sin(2 * math.pi * 1.3 * t) + 0.06 * math.sin(2 * math.pi * 2.9 * t + .7) + 0.04 * math.sin(2 * math.pi * 5.3 * t + 2.1)
        tw = 0.8 + 0.2 * math.sin(2 * math.pi * t / 3.1)
        tr = 0.55 + 0.45 * math.sin(2 * math.pi * t / 2.3 + .5) ** 2
        warm = (0.09 * fl) * self.lan_soft + (0.22 * fl) * self.lan_core + (0.32 * tw) * self.star_halo + (0.42 * tr) * self.star_rays
        cool = sum((0.5 + 0.5 * math.sin(2 * math.pi * t / (1.7 + 0.7 * k) + 2 * k)) * self.sky[k] for k in range(3))
        L = cv2.remap(np.dstack([warm, cool]), mx, my, cv2.INTER_LINEAR)
        img += L[:, :, :1] * np.array([1.0, 0.78, 0.45], np.float32) + L[:, :, 1:] * np.array([0.85, 0.9, 1.0], np.float32)
        # mist
        off = int(t * 14) % (2 * W)
        a = self.fogmask * self.fog[:, off:off + W] * 0.16
        img = img * (1 - a[..., None]) + a[..., None] * np.array([0.32, 0.42, 0.62], np.float32)
        img *= 1 + 0.012 * math.sin(2 * math.pi * t / 6.4)
        # particles
        buf = np.zeros((H, W), np.float32)
        m = self.motes
        for k in range(len(m['x'])):
            x = 80 + (m['x'][k] * 1020 + m['vx'][k] * t + 10 * math.sin(m['f'][k] * t + m['ph'][k])) % 1020
            yr = (m['y'][k] * 800 + m['vy'][k] * t) % 800
            y = 100 + yr
            b = m['b'][k] * smooth(yr / 120) * smooth((800 - yr) / 120) * (0.6 + 0.4 * math.sin(1.7 * t + m['ph'][k]))
            self.splat(buf, x, y, m['s'][k], b * 0.6)
        if praise > 0.01:
            g = self.gold
            for k in range(len(g['x'])):
                x = (g['x'][k] * (W + 200) + g['vx'][k] * 2 * t + 16 * math.sin(g['f'][k] * t + g['ph'][k])) % (W + 200) - 100
                yr = (g['y'][k] * (H + 200) + g['vy'][k] * t) % (H + 200)
                b = g['b'][k] * praise * (0.55 + 0.45 * math.sin(2.3 * t + g['ph'][k]))
                self.splat(buf, x, yr - 100, g['s'][k], b)
        img += buf[..., None] * np.array([1.0, 0.82, 0.52], np.float32)
        # visualizer
        self.visualizer(img, i, t)
        # lyrics and cards
        for c in self.cards:
            c.draw(img, t, self)
        for ln in self.lines:
            if ln.s - 0.3 <= t <= ln.e + 0.8:
                ln.draw(img, t, self)
        return np.clip(img * 255 + 0.5, 0, 255).astype(np.uint8)

    def visualizer(self, img, i, t):
        k = smooth((t - 8) / 2) * smooth((D - 2 - t) / 2)
        if k <= 0: return
        v = self.bands[min(i, len(self.bands) - 1)]
        bw, bh = 760, 120
        x0, y0 = PANEL_X - bw // 2, 640
        base = 70                                   # bars rise above, a softer reflection falls below
        buf = np.zeros((bh, bw), np.float32)
        nb = len(v)
        for j in range(nb):
            h = 2 + 44 * float(v[j])
            fade = 1 - (j / nb) ** 2 * 0.6
            for sgn in (-1, 1):
                xc = bw / 2 + sgn * (j + 0.5) * 9
                xa, xb = int(round(xc - 1.8)), int(round(xc + 1.8))
                cv2.rectangle(buf, (xa, int(round(base - h))), (xb, base - 1), fade, -1, cv2.LINE_AA)
                cv2.rectangle(buf, (xa, base + 2), (xb, int(round(base + 2 + h * 0.45))), 0.28 * fade, -1, cv2.LINE_AA)
        glow = cv2.GaussianBlur(buf, (0, 0), 6)
        a = np.clip(buf * 0.92 + glow * 0.55, 0, 1) * k
        grad = np.linspace(0, 1, bh, dtype=np.float32)[:, None, None]
        col = (1 - grad) * np.array([1.0, 0.93, 0.74], np.float32) + grad * np.array([0.98, 0.72, 0.32], np.float32)
        reg = img[y0:y0 + bh, x0:x0 + bw]
        img[y0:y0 + bh, x0:x0 + bw] = reg * (1 - a[..., None]) + col * a[..., None]

# ---------------------------------------------------------------- text sprites
PAD = 50
GOLD = ([1.0, 0.96, 0.82], [0.98, 0.82, 0.47], [0.86, 0.58, 0.25])
CREAM = ([1.0, 1.0, 0.98], [0.99, 0.95, 0.86], [0.93, 0.84, 0.66])

class Sprite:
    """Text rendered once: blur levels of the premultiplied core, a halo (shadow + glow), word cells."""
    def __init__(self, rows, accent=False, glow=None):
        fonts = [f for r in rows for _, f in r]
        asc = max(f.getmetrics()[0] for f in fonts); desc = max(f.getmetrics()[1] for f in fonts)
        lh = int((asc + desc) * 1.08)
        widths = [[f.getlength(w) for w, f in r] for r in rows]
        sp = [r[0][1].getlength(' ') for r in rows]
        roww = [sum(ws) + sp[i] * (len(ws) - 1) for i, ws in enumerate(widths)]
        Wd, Ht = int(max(roww)) + 2 * PAD, lh * len(rows) + 2 * PAD
        mask = Image.new('L', (Wd, Ht), 0); dr = ImageDraw.Draw(mask)
        self.cells = []
        for ri, r in enumerate(rows):
            x = PAD + (max(roww) - roww[ri]) / 2; y = PAD + ri * lh
            xs = []
            for (w, f), wd in zip(r, widths[ri]):
                dr.text((x, y), w, font=f, fill=255); xs.append((x, x + wd)); x += wd + sp[ri]
            y0 = 0 if ri == 0 else PAD + ri * lh
            y1 = Ht if ri == len(rows) - 1 else PAD + (ri + 1) * lh
            for k, (a, b) in enumerate(xs):
                c0 = 0 if k == 0 else int((xs[k - 1][1] + a) / 2)
                c1 = Wd if k == len(xs) - 1 else int((b + xs[k + 1][0]) / 2)
                self.cells.append((c0, y0, c1, y1))
        self.end = (int(xs[-1][1]) + 6, PAD + (len(rows) - 1) * lh + int(lh * 0.42))
        m = np.asarray(mask, np.float32) / 255
        top, mid, bot = (np.array(c, np.float32) for c in (GOLD if accent else CREAM))
        g = np.zeros((Ht, 1), np.float32)
        for ri in range(len(rows)):
            y0 = PAD + ri * lh; yy = np.clip((np.arange(Ht) - y0 - lh * 0.12) / (lh * 0.8), 0, 1)
            sel = (np.arange(Ht) >= y0 - PAD // 2) & (np.arange(Ht) < y0 + lh + PAD // 2)
            g[sel, 0] = yy[sel]
        g = g[..., None]
        fill = np.where(g < 0.5, top + (mid - top) * (g * 2), mid + (bot - mid) * (g * 2 - 1))
        e = cv2.dilate(m, np.ones((5, 5), np.uint8))
        ea = np.clip(e - m, 0, 1) * 0.55
        navy = np.array([0.03, 0.05, 0.12], np.float32)
        a = m + ea * (1 - m)
        rgb = fill * m[..., None] + navy * (ea * (1 - m))[..., None]
        self.core = [(rgb, a)]
        for s in (3, 9):
            self.core.append((cv2.GaussianBlur(rgb, (0, 0), s), cv2.GaussianBlur(a, (0, 0), s)))
        sh = np.roll(m, 6, 0)
        sa = cv2.GaussianBlur(sh, (0, 0), 9) * 0.7
        ga = cv2.GaussianBlur(m, (0, 0), 18) * (glow if glow is not None else (0.6 if accent else 0.3))
        gcol = np.array([1.0, 0.74, 0.36] if accent else [1.0, 0.86, 0.6], np.float32)
        ha = ga + sa * (1 - ga)
        self.halo = (gcol * ga[..., None] + np.array([0.01, 0.02, 0.06], np.float32) * (sa * (1 - ga))[..., None], ha)
        self.size = (Wd, Ht)

    def core_at(self, b):
        b = min(max(b, 0.0), 1.0)
        if b < 0.5:
            u = b * 2; (r0, a0), (r1, a1) = self.core[0], self.core[1]
        else:
            u = b * 2 - 1; (r0, a0), (r1, a1) = self.core[1], self.core[2]
        return r0 + (r1 - r0) * u, a0 + (a1 - a0) * u

def blend(img, rgb, a, x, y, k=1.0):
    h, w = a.shape
    x0, y0 = max(0, x), max(0, y); x1, y1 = min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0: return
    sa = a[y0 - y:y1 - y, x0 - x:x1 - x] * k; sr = rgb[y0 - y:y1 - y, x0 - x:x1 - x] * k
    img[y0:y1, x0:x1] = img[y0:y1, x0:x1] * (1 - sa[..., None]) + sr

def add_glint(img, g, x, y, k):
    h, w = g.shape
    x0, y0 = max(0, x), max(0, y); x1, y1 = min(W, x + w), min(H, y + h)
    if x1 > x0 and y1 > y0:
        img[y0:y1, x0:x1] += (g[y0 - y:y1 - y, x0 - x:x1 - x] * k)[..., None] * np.array([1.0, 0.86, 0.55], np.float32)

def draw_words(img, sp, cx, cy, states, shimmer=None):
    """states: per cell (alpha, dy, blur)."""
    Wd, Ht = sp.size
    ox, oy = int(cx - Wd / 2), int(cy - Ht / 2)
    hr, ha = sp.halo
    cache = {}
    for (c0, r0, c1, r1), (al, dy, bl) in zip(sp.cells, states):
        if al <= 0.003: continue
        y = oy + int(round(dy))
        blend(img, hr[r0:r1, c0:c1], ha[r0:r1, c0:c1], ox + c0, y + r0, al)
        key = round(bl, 2)
        if key not in cache: cache[key] = sp.core_at(bl)
        cr, ca = cache[key]
        cr = cr[r0:r1, c0:c1]; ca = ca[r0:r1, c0:c1]
        if shimmer is not None:
            band = shimmer[r0:r1, c0:c1]
            cr = cr + (band * ca)[..., None] * np.array([0.9, 0.85, 0.7], np.float32)
        blend(img, cr, ca, ox + c0, y + r0, al)

def shimmer_band(sp, u):
    Wd, Ht = sp.size
    y, x = np.mgrid[:Ht, :Wd].astype(np.float32)
    xc = -0.3 * Wd + u * 1.6 * Wd
    return (0.55 * np.exp(-((x + 0.45 * (y - Ht / 2) - xc) / 42) ** 2)).astype(np.float32)

def fit_rows(words, size):
    font = ImageFont.truetype(FONT, size)
    def width(r): return sum(font.getlength(w) for w in r) + font.getlength(' ') * (len(r) - 1)
    if width(words) <= MAXW: return [words], font
    best = None
    for k in range(1, len(words)):
        mw = max(width(words[:k]), width(words[k:]))
        if best is None or mw < best[0]: best = (mw, [words[:k], words[k:]])
    rows = best[1]
    if best[0] > MAXW:
        font = ImageFont.truetype(FONT, int(size * MAXW / best[0]))
    return rows, font

class Line:
    def __init__(self, s, e, text, accent, nxt):
        self.s, self.e, self.text, self.accent = s, e, text, accent
        words = text.split()
        rows, font = fit_rows(words, 104 if accent else 94)
        self.sp = Sprite([[(w, font) for w in r] for r in rows], accent)
        self.gap = (nxt - e) if nxt is not None else 99
        self.n = len(words)

    def draw(self, img, t, sc):
        out_d = 0.45 if self.gap < 0.5 else 0.9
        q = smooth((t - (self.e - 0.06)) / out_d)
        st = []
        for k in range(self.n):
            p = ease((t - (self.s - 0.14 + k * 0.075)) / 0.62)
            st.append((p * (1 - q), 26 * (1 - p) - 36 * q, max(1 - p, 0.7 * q)))
        sh = None
        dur = self.e - self.s
        if dur > 1.6 or self.accent:
            u = (t - (self.s + 0.35)) / 1.1
            if 0 < u < 1: sh = shimmer_band(self.sp, u)
        draw_words(img, self.sp, PANEL_X, PANEL_Y, st, sh)
        if self.accent:
            k = math.sin(math.pi * min(max((t - self.s - 0.25) / 0.9, 0), 1)) * (1 - q)
            if k > 0.01:
                Wd, Ht = self.sp.size
                gx = int(PANEL_X - Wd / 2 + self.sp.end[0]) - 60; gy = int(PANEL_Y - Ht / 2 + self.sp.end[1]) - 60
                add_glint(img, sc.glint, gx, gy, 0.8 * k)

def load_lines():
    rows = []
    for l in open('Zemenkir.ass', encoding='utf8'):
        if not l.startswith('Dialogue:'): continue
        f = l.rstrip('\n').split(',', 9)
        def ts(x):
            h, m, s = x.split(':'); return int(h) * 3600 + int(m) * 60 + float(s)
        tags = re.findall(r'\{[^}]*\}', f[9])
        rows.append((ts(f[1]), ts(f[2]), re.sub(r'\{[^}]*\}', '', f[9]).strip(), any('\\c&H' in g for g in tags)))
    return [Line(s, e, x, a, rows[i + 1][0] if i + 1 < len(rows) else None) for i, (s, e, x, a) in enumerate(rows)]

class Card:
    """Opening and closing title: title words, a gold rule drawn from the centre, channel line."""
    def __init__(self, t0, t1):
        self.t0, self.t1 = t0, t1
        ft = ImageFont.truetype(FONT, 132)
        self.title = Sprite([[(w, ft) for w in 'ኦ ዝ መንክር ወዕጹብ'.split()]], True, 0.7)
        fl = ImageFont.truetype(LATIN, 40); fe = ImageFont.truetype(FONT, 46)
        self.sub = Sprite([[('ልደት', fe), ('·', fl), ('CHRISTMAS', fl), ('MEZMUR', fl)]], False, 0.25)
        self.chan = Sprite([[('seb', fl), ('tibeb', fl), ('ሰብ', fe), ('ጥበብ', fe)]], False, 0.25)

    def draw(self, img, t, sc):
        if not (self.t0 - 0.2 <= t <= self.t1 + 1.2): return
        q = smooth((t - self.t1) / 1.1)
        st = []
        for k in range(len(self.title.cells)):
            p = ease((t - (self.t0 + k * 0.2)) / 1.0)
            st.append((p * (1 - q), 30 * (1 - p) - 30 * q, max(1 - p, 0.8 * q)))
        u = (t - (self.t0 + 1.4)) / 1.6
        draw_words(img, self.title, PANEL_X, 400, st, shimmer_band(self.title, u) if 0 < u < 1 else None)
        r = ease((t - (self.t0 + 1.2)) / 1.4) * (1 - q)
        if r > 0.005:
            half = int(300 * r); y = 498
            seg = img[y - 1:y + 2, PANEL_X - half:PANEL_X + half]
            fade = np.abs(np.linspace(-1, 1, 2 * half, dtype=np.float32))
            a = (1 - fade ** 3)[None, :, None] * np.array([[0.4], [0.9], [0.4]], np.float32)[:, :, None] * (1 - q)
            img[y - 1:y + 2, PANEL_X - half:PANEL_X + half] = seg * (1 - a) + np.array([0.95, 0.76, 0.42], np.float32) * a
            k = r * (1 - q)
            add_glint(img, sc.glint, PANEL_X - 60, y - 60, 0.7 * k)
        for spr, y, d0 in ((self.sub, 560, 2.0), (self.chan, 640, 2.6)):
            p = ease((t - (self.t0 + d0)) / 1.0)
            draw_words(img, spr, PANEL_X, y, [(p * (1 - q) * 0.92, 16 * (1 - p) - 20 * q, max(1 - p, 0.8 * q))] * len(spr.cells))

def make_cards():
    return [Card(7.2, 28.4), Card(427.2, D - 3.2)]

# ---------------------------------------------------------------- audio bands
def bands():
    if os.path.exists('build/bands.npy'): return
    sr, x = wavfile.read('audio/song.wav')
    x = x.astype(np.float32)
    if x.ndim > 1: x = x.mean(1)
    x /= np.abs(x).max() + 1e-9
    n = 4096; win = np.hanning(n).astype(np.float32)
    freqs = np.fft.rfftfreq(n, 1 / sr)
    edges = np.geomspace(55, 9000, 41)
    idx = [(np.searchsorted(freqs, edges[j]), max(np.searchsorted(freqs, edges[j + 1]), np.searchsorted(freqs, edges[j]) + 1)) for j in range(40)]
    out = np.zeros((N, 40), np.float32)
    xp = np.pad(x, (n, n))
    for i in range(N):
        c = int((i + 0.5) / FPS * sr) + n
        mag = np.abs(np.fft.rfft(xp[c - n // 2:c + n // 2] * win)) ** 2
        out[i] = [10 * np.log10(mag[a:b].mean() + 1e-12) for a, b in idx]
    lo = np.percentile(out, 25, 0); hi = np.percentile(out, 99, 0)
    v = np.clip((out - lo) / (hi - lo + 1e-6), 0, 1) ** 1.4
    sm = np.zeros_like(v)
    for i in range(N):
        prev = sm[i - 1] if i else v[0]
        sm[i] = np.where(v[i] > prev, prev + (v[i] - prev) * 0.7, prev + (v[i] - prev) * 0.22)
    np.save('build/bands.npy', sm)

# ---------------------------------------------------------------- entry points
def segment(k):
    sc = Scene()
    a, b = k * N // WORKERS, (k + 1) * N // WORKERS
    p = subprocess.Popen([FFMPEG, '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
                          '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '12', '-pix_fmt', 'yuv420p', '-threads', '3',
                          f'build/seg{k}.mp4'], stdin=subprocess.PIPE)
    import time; t0 = time.time()
    for i in range(a, b):
        p.stdin.write(sc.frame(i).tobytes())
        if (i - a) % 240 == 0: print(f'seg{k} {i - a}/{b - a} {time.time() - t0:.0f}s', flush=True)
    p.stdin.close(); p.wait()
    print(f'seg{k} done', flush=True)

if __name__ == '__main__':
    os.makedirs('build/stills', exist_ok=True)
    bands()
    cmd = sys.argv[1]
    if cmd == 'stills':
        sc = Scene()
        for s in sys.argv[2:]:
            i = round(float(s) * FPS)
            Image.fromarray(sc.frame(i)).save(f'build/stills/{float(s):07.2f}.png')
        print('stills ok')
    elif cmd == 'seg':
        segment(int(sys.argv[2]))
    elif cmd == 'render':
        ps = [subprocess.Popen([sys.executable, 'lyric.py', 'seg', str(k)]) for k in range(WORKERS)]
        assert all(p.wait() == 0 for p in ps)
        open('build/segs.txt', 'w').write(''.join(f"file 'seg{k}.mp4'\n" for k in range(WORKERS)))
        subprocess.check_call([FFMPEG, '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', 'build/segs.txt', '-c', 'copy', 'build/scene.mp4'])
        print('render done')
