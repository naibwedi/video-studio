"""lyric-panel: one painting brought to life, with the lyrics in a panel beside it.

What it draws (all driven by project.json; first used for the zemenkir-christmas-lyric edition):
- a slow 2.5D camera over the background, using a depth map (made automatically with Depth Anything V2 Small, or given)
- optional lights placed on the painting: flickering lanterns and a twinkling star with rays, sky stars, drifting mist
- warm dust motes, and gold dust in the "praise" windows (with a gentle extra push-in)
- the lyrics: words rise in from a soft blur, a light sweep crosses each line, accent lines are gold with a star glint
- an opening and closing title card (title, gold rule, subtitle, channel name)
- a gold audio visualizer under the lyrics, driven by the song
Then a finishing pass adds the brand intro, grade, highlight glow, navy vignette, credits bar, corner logo, grain and the song.

The moving picture and the text are rendered as two separate layers (build/layout/scene.mp4 and scene_text.mp4), each cached:
a lyric, title or credits fix re-renders only the text layer and the finish, not the picture.

9:16 (`studio build <name> --size 9x16`, or `studio short <name>`): a 30-60 s Short from the chorus, the painting on top,
the lyrics, visualizer, title and a credits line below. Written to exports/<name>/<name>_9x16_short.mp4.

project.json:
  "layout": {
    "kind": "lyric-panel",
    "background": "assets/bg.png",          painting, any size (cropped to 16:9)
    "depth": "assets/depth.png",            optional, 16-bit, near = bright; made and cached in build/ when left out
    "font": "bela-bereka",                  a font id from core/fonts.py or a .ttf path; default: the brand lyric font
    "panel": {"x": 1440, "y": 470, "width": 820},       where the lyric lines sit (centre) and how wide they may be
    "accent": ["ኦ ዝ መንክር"],                  lines containing any of these are gold, with a glint
    "title": "...", "subtitle": "...",      title card text (default: the project title before " · ", no subtitle)
    "cards": [[7.2, 28.4], [427.2, 452.2]], when the title card shows (default: the instrumental opening and ending)
    "praise": [[30.1, 101.3]],              gold dust windows
    "lights": [{"kind": "lantern", "x": 372, "y": 440}, {"kind": "star", "x": 1573, "y": 178}],   in background pixels
    "sky_stars": {"count": 75, "x": [0.47, 1.0], "y": [0.0, 0.5]},   twinkling stars where the depth map is far
    "mist": {"x": 0.38, "y": 0.5}, "motes": {...}, "visualizer": {"y": 640, "start": 8}, "camera": {"zoom": 0.03, "pan": [24, 17]},
    "vignette": "assets/vignette.png"       optional; default: a navy edge vignette in the brand colour
    "short": {"from": 30.1, "to": 75, "focus": 0.35, ...}    9:16 Short: the part of the song (default: the best chorus part),
                                            where the painting is cropped (0 = left edge, 1 = right edge), panel/title/footer heights
  }
"""
import hashlib, json, math, os, subprocess, sys, time
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from .. import brand, fonts, overlays, paths, project, render

W, H = 1920, 1080                       # the frame
PW, PH = 1920, 1080                     # the painting area: the whole frame in 16:9, the top of the frame in 9:16
SW, SH = 2208, 1242                     # source canvas, 15% larger than the painting area
SIZE = "16x9"
LATIN = os.path.join(paths.FONTS_DIR, "georgia.ttf")
VERSION = "3"   # 2: punctuation the font lacks is swapped for a look-alike it has; 3: text is its own layer, 9:16 short
DEFAULTS = {
    "panel": {"x": 1440, "y": 470, "width": 820},
    "accent": [], "praise": [], "lights": [], "sky_stars": None,
    "mist": {"x": 0.38, "y": 0.5},
    "motes": {"x": 80, "w": 1020, "y": 100, "h": 800, "count": 70},
    "visualizer": {"y": 640},
    "camera": {"zoom": 0.03, "pan": [24, 17]},
    "workers": 4,
    "short": {"focus": 0.5, "length": [30, 60], "picture_h": 1152, "title_y": 1245, "panel_y": 1470, "width": 940,
              "visualizer_y": 1640, "footer_y": 1815},
}

# set by configure(p) before anything is drawn (one project per process)
FPS, D, N = 24, 0.0, 0
PANEL_X, PANEL_Y, MAXW = 1440, 470, 820
FONT = None
CFG = {}


def cv():
    import cv2
    return cv2


def font_path(p, ref):
    if ref in fonts.FONTS:
        f = fonts.FONTS[ref][1]
        return os.path.join(fonts.LIB, f) if f else os.path.join(paths.FONTS_DIR, "ebrima.ttf")
    return project.resolve_file(p, ref)


def config(p):
    c = project.merge(DEFAULTS, p.get("layout") or {})
    if not c.get("background"):
        raise SystemExit('The lyric-panel layout needs "background": a painting or photo, e.g. "assets/bg.png"')
    c["_bg"] = project.resolve_file(p, c["background"])
    c["_font"] = font_path(p, c.get("font") or p.get("brand_font") or "ebrima")
    c["title"] = c.get("title") or p["title"].split(" · ")[0].strip()
    c.setdefault("subtitle", "")
    c.setdefault("cards", auto_cards(p))
    intro = brand.intro_cfg(p)
    c["visualizer"].setdefault("start", (intro["length"] if intro else 0) + 1.5)
    return c


def auto_cards(p):
    """Title card in the instrumental opening and ending (where no lyric is on screen)."""
    dur = p["duration"]
    intro = brand.intro_cfg(p)
    lines = p["subtitles"]["lines"]
    first = min((float(l["start"]) for l in lines), default=dur)
    last = max((float(l["end"]) for l in lines), default=0.0)
    a = (intro["length"] if intro else 0) + 0.7
    out = []
    if first - 1.7 - a >= 5:
        out.append([a, first - 1.7])
    if dur - 3.2 - (last + 2) >= 5:
        out.append([last + 2, dur - 3.2])
    return out


def configure(p, size="16x9"):
    global FPS, D, N, PANEL_X, PANEL_Y, MAXW, FONT, CFG, W, H, PW, PH, SW, SH, SIZE
    CFG = config(p)
    FPS, D = p["fps"], p["duration"]
    N = round(D * FPS)
    SIZE = size
    if size == "9x16":
        sh = CFG["short"]
        W, H = 1080, 1920
        PW, PH = 1080, int(sh["picture_h"])
        PANEL_X, PANEL_Y, MAXW = W // 2, int(sh["panel_y"]), int(sh["width"])
        if CFG.get("visualizer"):
            CFG["visualizer"] = dict(CFG["visualizer"], y=int(sh["visualizer_y"]))
        if CFG.get("motes"):
            CFG["motes"] = {"x": 40, "w": 1000, "y": 80, "h": PH - 200, "count": 55}
        CFG["cards"] = []
    else:
        W, H = 1920, 1080
        PW, PH = W, H
        PANEL_X, PANEL_Y, MAXW = int(CFG["panel"]["x"]), int(CFG["panel"]["y"]), int(CFG["panel"]["width"])
    SW, SH = int(round(PW * 1.15)), int(round(PH * 1.15))
    FONT = CFG["_font"]
    return CFG


# punctuation that many Ge'ez fonts lack, and look-alikes they usually have (Bela Bereka has no ' but has ’)
LOOKALIKE = {"'": ["\u2019", "\u02bc"], "`": ["\u2018"], '"': ["\u201d"], "\u02bc": ["\u2019"]}
_CMAPS = {}


def font_cmap(path):
    if path not in _CMAPS:
        try:
            from fontTools.ttLib import TTFont
            _CMAPS[path] = set(TTFont(path, lazy=True).getBestCmap() or {})
        except Exception:
            _CMAPS[path] = None
    return _CMAPS[path]


def drawable(text, path=None):
    """The text with any character the font cannot draw replaced by a look-alike it can (else left as is)."""
    cm = font_cmap(path or FONT)
    if not cm:
        return text
    out = []
    for ch in text:
        if ord(ch) not in cm:
            ch = next((r for r in LOOKALIKE.get(ch, []) if ord(r) in cm), ch)
        out.append(ch)
    return "".join(out)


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


def imread(path, flags=None):
    c = cv()
    return c.imdecode(np.fromfile(path, np.uint8), c.IMREAD_COLOR if flags is None else flags)   # works with any path (imread fails on non-ASCII)


def crop_aspect(a, aspect, focus=0.5):
    """Crop a picture to an aspect ratio; focus = where the crop sits across a wide picture (0 left, 1 right). -> (crop, x0, y0)"""
    h, w = a.shape[:2]
    if abs(w / h - aspect) < 0.01:
        return a, 0, 0
    if w / h > aspect:
        nw = int(round(h * aspect)); x = int(round(min(max(focus * w - nw / 2, 0), w - nw)))
        return a[:, x:x + nw], x, 0
    nh = int(round(w / aspect)); y = (h - nh) // 2
    return a[y:y + nh], 0, y


def crop169(a):
    return crop_aspect(a, 16 / 9)[0]


# ---------------------------------------------------------------- depth and audio bands (cached in build/)
def depth_path(p):
    c = CFG
    if c.get("depth"):
        return project.resolve_file(p, c["depth"])
    out = os.path.join(p["_dir"], "build", "depth.png")
    st = os.stat(c["_bg"])
    stamp = f"{paths.rel(c['_bg'])}|{st.st_size}|{int(st.st_mtime)}"
    if os.path.exists(out) and os.path.exists(out + ".key") and open(out + ".key").read() == stamp:
        return out
    print("  making a depth map of the background (Depth Anything V2 Small; the first run downloads the model)...", flush=True)
    from transformers import pipeline
    img = Image.open(c["_bg"]).convert("RGB")
    pipe = pipeline("depth-estimation", model="depth-anything/Depth-Anything-V2-Small-hf", device="cpu")
    d = np.array(pipe(img)["predicted_depth"].squeeze(), dtype=np.float32)
    d = np.array(Image.fromarray(d).resize(img.size, Image.BICUBIC))
    d = (d - d.min()) / (d.max() - d.min())
    os.makedirs(os.path.dirname(out), exist_ok=True)
    Image.fromarray((d * 65535).astype(np.uint16)).save(out)
    open(out + ".key", "w").write(stamp)
    return out


def bands_path(p):
    """40 log-spaced loudness bands per frame of the song, smoothed (fast attack, slow release)."""
    out = os.path.join(p["_dir"], "build", "bands.npy")
    if os.path.exists(out) and len(np.load(out, mmap_mode="r")) == N:
        return out
    print("  analysing the song for the visualizer...", flush=True)
    audio = p["_audio"]
    if audio.lower().endswith(".wav"):
        from scipy.io import wavfile
        sr, x = wavfile.read(audio)
        x = x.astype(np.float32)
        if x.ndim > 1:
            x = x.mean(1)
    else:
        sr = 44100
        r = subprocess.run([paths.ffmpeg(), "-v", "error", "-i", audio, "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"], capture_output=True, check=True)
        x = np.frombuffer(r.stdout, np.float32).copy()
    x /= np.abs(x).max() + 1e-9
    n = 4096; win = np.hanning(n).astype(np.float32)
    freqs = np.fft.rfftfreq(n, 1 / sr)
    edges = np.geomspace(55, 9000, 41)
    idx = [(np.searchsorted(freqs, edges[j]), max(np.searchsorted(freqs, edges[j + 1]), np.searchsorted(freqs, edges[j]) + 1)) for j in range(40)]
    res = np.zeros((N, 40), np.float32)
    xp = np.pad(x, (n, n))
    for i in range(N):
        c = int((i + 0.5) / FPS * sr) + n
        mag = np.abs(np.fft.rfft(xp[c - n // 2:c + n // 2] * win)) ** 2
        res[i] = [10 * np.log10(mag[a:b].mean() + 1e-12) for a, b in idx]
    lo = np.percentile(res, 25, 0); hi = np.percentile(res, 99, 0)
    v = np.clip((res - lo) / (hi - lo + 1e-6), 0, 1) ** 1.4
    sm = np.zeros_like(v)
    for i in range(N):
        prev = sm[i - 1] if i else v[0]
        sm[i] = np.where(v[i] > prev, prev + (v[i] - prev) * 0.7, prev + (v[i] - prev) * 0.22)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    np.save(out, sm)
    return out


# ---------------------------------------------------------------- scene
class Layer:
    """The text layer of one frame: premultiplied colour c and coverage a (composited as scene * (1 - a) + c)."""
    def __init__(self):
        self.c = np.zeros((H, W, 3), np.float32)
        self.a = np.zeros((H, W), np.float32)
        self.used = False
        self.box = None          # the part drawn on: (x0, y0, x1, y1)

    def touch(self, x0, y0, x1, y1):
        self.used = True
        b = self.box
        self.box = (x0, y0, x1, y1) if b is None else (min(b[0], x0), min(b[1], y0), max(b[2], x1), max(b[3], y1))

    def clear(self):
        if self.used:
            x0, y0, x1, y1 = self.box
            self.c[y0:y1, x0:x1] = 0; self.a[y0:y1, x0:x1] = 0
            self.used, self.box = False, None


def compose(pic, layer):
    """Picture (uint8 RGB) with the text layer on top."""
    if layer is None or not layer.used:
        return pic
    out = pic.astype(np.float32) / 255 * (1 - layer.a[..., None]) + layer.c
    return np.clip(out * 255 + 0.5, 0, 255).astype(np.uint8)


class Scene:
    def __init__(self, p, pic=True, text=True):
        self.pic, self.text = pic, text
        if pic:
            self._init_picture(p)
        if text:
            self.lines = load_lines(p)
            self.cards = [Card(float(a), float(b)) for a, b in CFG["cards"]]
            self.header = Header(p) if SIZE == "9x16" else None
            g = np.zeros((121, 121), np.float32)
            g += gauss((121, 121), 60, 60, 55, 1.6) + gauss((121, 121), 60, 60, 1.6, 40) + 1.4 * gauss((121, 121), 60, 60, 5)
            self.glint = g
            self.layer = Layer()

    def _init_picture(self, p):
        c2 = cv()
        c = CFG
        focus = float(c["short"].get("focus", 0.5)) if SIZE == "9x16" else 0.5
        bg, bx0, by0 = crop_aspect(imread(c["_bg"]), PW / PH, focus)
        bw = bg.shape[1]
        self.bg = c2.resize(bg[:, :, ::-1].astype(np.float32) / 255, (SW, SH), interpolation=c2.INTER_AREA)
        d = imread(depth_path(p), c2.IMREAD_UNCHANGED).astype(np.float32) / 65535
        if d.ndim == 3:
            d = d[..., 0]
        d = crop_aspect(d, PW / PH, focus)[0]
        d = c2.GaussianBlur(c2.resize(d, (SW, SH), interpolation=c2.INTER_AREA), (0, 0), 5)
        ox, oy = (SW - PW) // 2, (SH - PH) // 2
        self.rel = d[oy:oy + PH, ox:ox + PW] - 0.3           # depth relative to the focus plane
        X, Y = np.meshgrid(np.arange(PW, dtype=np.float32), np.arange(PH, dtype=np.float32))
        self.cx, self.cy = X - PW / 2, Y - PH / 2
        # light fields in source space (they move with the parallax)
        s = SW / bw
        z = np.zeros((SH, SW), np.float32)
        self.lan_soft, self.lan_core, self.star_halo, self.star_rays = z, z, z, z
        stars = []
        for L in c["lights"]:
            lx, ly = (float(L["x"]) - bx0) * s, (float(L["y"]) - by0) * s
            if L.get("kind", "lantern") == "star":
                self.star_halo = self.star_halo + gauss((SH, SW), lx, ly, 50)
                self.star_rays = self.star_rays + (gauss((SH, SW), lx, ly, 210, 2.2) + gauss((SH, SW), lx, ly, 2.2, 160))
                stars.append((lx, ly))
            else:
                self.lan_soft = self.lan_soft + gauss((SH, SW), lx, ly, 240)
                self.lan_core = self.lan_core + gauss((SH, SW), lx, ly, 46)
        self.has_warm = bool(c["lights"])
        rng = np.random.default_rng(7)
        self.sky = None
        ss = c.get("sky_stars")
        if ss:
            self.sky = [np.zeros((SH, SW), np.float32) for _ in range(3)]
            (x0, x1), (y0, y1) = ss.get("x", [0.47, 1.0]), ss.get("y", [0.0, 0.5])
            n = tries = 0
            while n < int(ss.get("count", 75)) and tries < 20000:
                tries += 1
                x, y = rng.uniform(SW * x0, SW * x1 - 20), rng.uniform(max(20, SH * y0), SH * y1)
                if d[int(y), int(x)] > 0.12 or any(math.hypot(x - sx, y - sy) < 90 for sx, sy in stars):
                    continue
                r = rng.uniform(1.0, 1.9); a = rng.uniform(0.25, 0.75)
                xa, ya = int(x) - 8, int(y) - 8
                if xa < 0 or ya < 0 or xa + 17 > SW or ya + 17 > SH:
                    continue
                self.sky[n % 3][ya:ya + 17, xa:xa + 17] += a * gauss((17, 17), x - xa, y - ya, r)
                n += 1
        # valley mist (painting space, tileable horizontally)
        self.fog = None
        if c.get("mist"):
            low = rng.standard_normal((90, 240)).astype(np.float32)
            low = c2.GaussianBlur(np.tile(low, (1, 3)), (0, 0), 4)[:, 240:480]
            low = (low - low.min()) / (low.max() - low.min())
            tex = c2.resize(low, (2 * PW, PH), interpolation=c2.INTER_CUBIC)
            self.fog = np.concatenate([tex, tex], 1)
            yy = np.linspace(0, 1, PH, dtype=np.float32)[:, None]
            xx = np.linspace(0, 1, PW, dtype=np.float32)[None, :]
            far = np.clip(1 - (self.rel + 0.3 - 0.2) / 0.3, 0, 1)
            self.fogmask = (np.clip((yy - c["mist"].get("y", 0.5)) / 0.25, 0, 1) * np.clip((xx - c["mist"].get("x", 0.38)) / 0.2, 0, 1) * far).astype(np.float32)

        def parts(n, seed):
            r = np.random.default_rng(seed)
            return dict(x=r.uniform(0, 1, n), y=r.uniform(0, 1, n), ph=r.uniform(0, 6.3, n),
                        f=r.uniform(0.08, 0.3, n), s=r.uniform(0.8, 2.4, n), b=r.uniform(0.25, 0.65, n),
                        vx=r.uniform(-4, 4, n), vy=r.uniform(-14, -5, n))
        mo = c.get("motes")
        self.motes = parts(int(mo.get("count", 70)), 11) if mo else None
        self.gold = parts(150, 12)
        self.gold["vy"] = np.random.default_rng(13).uniform(6, 22, 150)
        big = np.random.default_rng(14).uniform(0, 1, 150) < 0.15
        self.gold["s"][big] = np.random.default_rng(15).uniform(4, 7, big.sum())
        self.gold["b"][big] *= 0.35
        self.kern = {}
        self.praise_w = [(float(a), float(b)) for a, b in c["praise"]]
        self.bands = np.load(bands_path(p)) if c.get("visualizer") else None
        # 9:16: the painting sits at the top and fades into a navy panel
        self.base = None
        if (PW, PH) != (W, H):
            nv = np.array(brand.navy(p)[:3], np.float32) / 255
            yy = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
            self.base = np.broadcast_to(nv * (1.25 - 0.35 * yy), (H, W, 3)).astype(np.float32).copy()
            ramp = np.clip((PH - np.arange(PH, dtype=np.float32)) / 300, 0, 1)
            self.pmask = (ramp * ramp * (3 - 2 * ramp))[:, None, None]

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
        if x1 <= 0 or y1 <= 0 or x0 >= W or y0 >= H:
            return
        kx0, ky0 = max(0, -x0), max(0, -y0)
        kx1, ky1 = k.shape[1] - max(0, x1 - W), k.shape[0] - max(0, y1 - H)
        buf[max(0, y0):min(H, y1), max(0, x0):min(W, x1)] += a * k[ky0:ky1, kx0:kx1]

    def frame(self, i):
        """The whole frame (picture and text), as the video shows it."""
        return compose(self.picture(i), self.text_layer(i) if self.text else None)

    def picture(self, i):
        """The moving picture without any text: camera, lights, mist, particles, visualizer."""
        c2 = cv()
        cam = CFG["camera"]
        t = i / FPS
        praise = sum(env(t, a, b, 4) for a, b in self.praise_w)
        # camera
        z = 1.0 + float(cam.get("zoom", 0.03)) * (0.5 - 0.5 * math.cos(2 * math.pi * t / 80)) + 0.015 * praise
        px = math.sin(2 * math.pi * t / 57)
        py = 0.6 * math.sin(2 * math.pi * t / 43 + 1.3)
        zz = 1 + (z - 1) * (1 + 1.2 * self.rel)
        pan = cam.get("pan", [24, 17])
        mx = SW / 2 + self.cx / zz - pan[0] * px * self.rel
        my = SH / 2 + self.cy / zz - pan[1] * py * self.rel
        img = c2.remap(self.bg, mx, my, c2.INTER_CUBIC, borderMode=c2.BORDER_REFLECT)
        # lights
        if self.has_warm or self.sky is not None:
            fl = 1 + 0.10 * math.sin(2 * math.pi * 1.3 * t) + 0.06 * math.sin(2 * math.pi * 2.9 * t + .7) + 0.04 * math.sin(2 * math.pi * 5.3 * t + 2.1)
            tw = 0.8 + 0.2 * math.sin(2 * math.pi * t / 3.1)
            tr = 0.55 + 0.45 * math.sin(2 * math.pi * t / 2.3 + .5) ** 2
            warm = (0.09 * fl) * self.lan_soft + (0.22 * fl) * self.lan_core + (0.32 * tw) * self.star_halo + (0.42 * tr) * self.star_rays
            cool = sum((0.5 + 0.5 * math.sin(2 * math.pi * t / (1.7 + 0.7 * k) + 2 * k)) * self.sky[k] for k in range(3)) if self.sky else np.zeros_like(warm)
            L = c2.remap(np.dstack([warm, cool]), mx, my, c2.INTER_LINEAR)
            img += L[:, :, :1] * np.array([1.0, 0.78, 0.45], np.float32) + L[:, :, 1:] * np.array([0.85, 0.9, 1.0], np.float32)
        # mist
        if self.fog is not None:
            off = int(t * 14) % (2 * PW)
            a = self.fogmask * self.fog[:, off:off + PW] * 0.16
            img = img * (1 - a[..., None]) + a[..., None] * np.array([0.32, 0.42, 0.62], np.float32)
        img *= 1 + 0.012 * math.sin(2 * math.pi * t / 6.4)
        if self.base is not None:
            full = self.base.copy()
            full[:PH] = full[:PH] * (1 - self.pmask) + img * self.pmask
            img = full
        # particles
        buf = np.zeros((H, W), np.float32)
        m = self.motes
        if m is not None:
            mo = CFG["motes"]
            mx0, mw, my0, mh = mo.get("x", 80), mo.get("w", 1020), mo.get("y", 100), mo.get("h", 800)
            for k in range(len(m["x"])):
                x = mx0 + (m["x"][k] * mw + m["vx"][k] * t + 10 * math.sin(m["f"][k] * t + m["ph"][k])) % mw
                yr = (m["y"][k] * mh + m["vy"][k] * t) % mh
                y = my0 + yr
                b = m["b"][k] * smooth(yr / 120) * smooth((mh - yr) / 120) * (0.6 + 0.4 * math.sin(1.7 * t + m["ph"][k]))
                self.splat(buf, x, y, m["s"][k], b * 0.6)
        if praise > 0.01:
            g = self.gold
            for k in range(len(g["x"])):
                x = (g["x"][k] * (W + 200) + g["vx"][k] * 2 * t + 16 * math.sin(g["f"][k] * t + g["ph"][k])) % (W + 200) - 100
                yr = (g["y"][k] * (H + 200) + g["vy"][k] * t) % (H + 200)
                b = g["b"][k] * praise * (0.55 + 0.45 * math.sin(2.3 * t + g["ph"][k]))
                self.splat(buf, x, yr - 100, g["s"][k], b)
        img += buf[..., None] * np.array([1.0, 0.82, 0.52], np.float32)
        if self.bands is not None:
            self.visualizer(img, i, t)
        return np.clip(img * 255 + 0.5, 0, 255).astype(np.uint8)

    def text_layer(self, i):
        """Title cards and lyric lines of frame i, drawn on their own layer."""
        t = i / FPS
        L = self.layer
        L.clear()
        if self.header is not None:
            self.header.draw(L, t, self)
        for card in self.cards:
            card.draw(L, t, self)
        for ln in self.lines:
            if ln.s - 0.3 <= t <= ln.e + 0.8:
                ln.draw(L, t, self)
        return L

    def visualizer(self, img, i, t):
        c2 = cv()
        vz = CFG["visualizer"]
        k = smooth((t - float(vz["start"])) / 2) * smooth((D - 2 - t) / 2)
        if k <= 0:
            return
        v = self.bands[min(i, len(self.bands) - 1)]
        bw, bh = 760, 120
        x0, y0 = PANEL_X - bw // 2, int(vz.get("y", 640))
        base = 70                                   # bars rise above, a softer reflection falls below
        buf = np.zeros((bh, bw), np.float32)
        nb = len(v)
        for j in range(nb):
            h = 2 + 44 * float(v[j])
            fade = 1 - (j / nb) ** 2 * 0.6
            for sgn in (-1, 1):
                xc = bw / 2 + sgn * (j + 0.5) * 9
                xa, xb = int(round(xc - 1.8)), int(round(xc + 1.8))
                c2.rectangle(buf, (xa, int(round(base - h))), (xb, base - 1), fade, -1, c2.LINE_AA)
                c2.rectangle(buf, (xa, base + 2), (xb, int(round(base + 2 + h * 0.45))), 0.28 * fade, -1, c2.LINE_AA)
        glow = c2.GaussianBlur(buf, (0, 0), 6)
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
        c2 = cv()
        fs = [f for r in rows for _, f in r]
        asc = max(f.getmetrics()[0] for f in fs); desc = max(f.getmetrics()[1] for f in fs)
        lh = int((asc + desc) * 1.08)
        widths = [[f.getlength(w) for w, f in r] for r in rows]
        sp = [r[0][1].getlength(" ") for r in rows]
        roww = [sum(ws) + sp[i] * (len(ws) - 1) for i, ws in enumerate(widths)]
        Wd, Ht = int(max(roww)) + 2 * PAD, lh * len(rows) + 2 * PAD
        mask = Image.new("L", (Wd, Ht), 0); dr = ImageDraw.Draw(mask)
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
        e = c2.dilate(m, np.ones((5, 5), np.uint8))
        ea = np.clip(e - m, 0, 1) * 0.55
        navy = np.array([0.03, 0.05, 0.12], np.float32)
        a = m + ea * (1 - m)
        rgb = fill * m[..., None] + navy * (ea * (1 - m))[..., None]
        self.core = [(rgb, a)]
        for s in (3, 9):
            self.core.append((c2.GaussianBlur(rgb, (0, 0), s), c2.GaussianBlur(a, (0, 0), s)))
        sh = np.roll(m, 6, 0)
        sa = c2.GaussianBlur(sh, (0, 0), 9) * 0.7
        ga = c2.GaussianBlur(m, (0, 0), 18) * (glow if glow is not None else (0.6 if accent else 0.3))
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


def blend(L, rgb, a, x, y, k=1.0):
    """Lay premultiplied rgb with coverage a over the text layer L at (x, y)."""
    h, w = a.shape
    x0, y0 = max(0, x), max(0, y); x1, y1 = min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0:
        return
    sa = a[y0 - y:y1 - y, x0 - x:x1 - x] * k; sr = rgb[y0 - y:y1 - y, x0 - x:x1 - x] * k
    L.c[y0:y1, x0:x1] = L.c[y0:y1, x0:x1] * (1 - sa[..., None]) + sr
    L.a[y0:y1, x0:x1] = L.a[y0:y1, x0:x1] * (1 - sa) + sa
    L.touch(x0, y0, x1, y1)


def add_glint(L, g, x, y, k):
    h, w = g.shape
    x0, y0 = max(0, x), max(0, y); x1, y1 = min(W, x + w), min(H, y + h)
    if x1 > x0 and y1 > y0:
        L.c[y0:y1, x0:x1] += (g[y0 - y:y1 - y, x0 - x:x1 - x] * k)[..., None] * np.array([1.0, 0.86, 0.55], np.float32)
        L.touch(x0, y0, x1, y1)


def draw_words(img, sp, cx, cy, states, shimmer=None):
    """states: per cell (alpha, dy, blur)."""
    Wd, Ht = sp.size
    ox, oy = int(cx - Wd / 2), int(cy - Ht / 2)
    hr, ha = sp.halo
    cache = {}
    for (c0, r0, c1, r1), (al, dy, bl) in zip(sp.cells, states):
        if al <= 0.003:
            continue
        y = oy + int(round(dy))
        blend(img, hr[r0:r1, c0:c1], ha[r0:r1, c0:c1], ox + c0, y + r0, al)
        key = round(bl, 2)
        if key not in cache:
            cache[key] = sp.core_at(bl)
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

    def width(r):
        return sum(font.getlength(w) for w in r) + font.getlength(" ") * (len(r) - 1)
    if width(words) <= MAXW or len(words) < 2:
        return [words], font
    best = None
    for k in range(1, len(words)):
        mw = max(width(words[:k]), width(words[k:]))
        if best is None or mw < best[0]:
            best = (mw, [words[:k], words[k:]])
    rows = best[1]
    if best[0] > MAXW:
        font = ImageFont.truetype(FONT, int(size * MAXW / best[0]))
    return rows, font


def ethiopic(word):
    return any(0x1200 <= ord(ch) <= 0x139F or 0x2D80 <= ord(ch) <= 0x2DDF or 0xAB00 <= ord(ch) <= 0xAB2F for ch in word)


def mixed(text, geez_size, latin_size):
    """Words in Ge'ez letters use the lyric font, other words Georgia (sizes chosen so both look the same height)."""
    fe, fl = ImageFont.truetype(FONT, geez_size), ImageFont.truetype(LATIN, latin_size)
    return [(drawable(w), fe) if ethiopic(w) else (w, fl) for w in text.split()]


class Line:
    def __init__(self, s, e, text, accent, nxt):
        self.s, self.e, self.text, self.accent = s, e, text, accent
        words = text.split() or [" "]
        rows, font = fit_rows(words, 104 if accent else 94)
        self.sp = Sprite([[(w, font) for w in r] for r in rows], accent)
        self.gap = (nxt - e) if nxt is not None else 99
        self.n = len(words)

    def draw(self, L, t, sc):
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
            if 0 < u < 1:
                sh = shimmer_band(self.sp, u)
        draw_words(L, self.sp, PANEL_X, PANEL_Y, st, sh)
        if self.accent:
            k = math.sin(math.pi * min(max((t - self.s - 0.25) / 0.9, 0), 1)) * (1 - q)
            if k > 0.01:
                Wd, Ht = self.sp.size
                gx = int(PANEL_X - Wd / 2 + self.sp.end[0]) - 60; gy = int(PANEL_Y - Ht / 2 + self.sp.end[1]) - 60
                add_glint(L, sc.glint, gx, gy, 0.8 * k)


def load_lines(p):
    acc = [a for a in CFG.get("accent") or [] if a]
    rows = [(float(l["start"]), float(l["end"]), drawable(l["text"].strip()), any(a in l["text"] for a in acc))
            for l in p["subtitles"]["lines"] if float(l["end"]) > float(l["start"]) and l["text"].strip()]
    rows.sort(key=lambda r: r[0])
    return [Line(s, e, x, a, rows[i + 1][0] if i + 1 < len(rows) else None) for i, (s, e, x, a) in enumerate(rows)]


def fitted(text, size, maxw):
    """The lyric font at size, smaller if text would be wider than maxw."""
    f = ImageFont.truetype(FONT, size)
    w = f.getlength(text)
    return ImageFont.truetype(FONT, max(20, int(size * maxw / w))) if w > maxw else f


class Header:
    """9:16 Short: the song title above the lyrics and a credits line at the bottom, for the whole clip."""
    def __init__(self, p):
        title = drawable(CFG["title"])
        ft = fitted(title, 78, MAXW)
        self.title = Sprite([[(w, ft) for w in title.split()]], True, 0.5)
        cr = brand.credits_cfg(p)
        singer = next((n for r, n in (cr["items"] if cr else []) if r.lower().startswith("singer")), "")
        foot = " · ".join(x for x in (singer, (p.get("channel") or {}).get("handle", "")) if x)
        self.foot = Sprite([mixed(foot, 40, 34)], False, 0.2) if foot else None
        sh = CFG["short"]
        self.ty, self.fy = int(sh["title_y"]), int(sh["footer_y"])

    def draw(self, L, t, sc):
        k = smooth((t - T0) / 0.8)
        draw_words(L, self.title, PANEL_X, self.ty, [(k, 0, 0)] * len(self.title.cells))
        if self.foot is not None:
            draw_words(L, self.foot, PANEL_X, self.fy, [(0.9 * k, 0, 0)] * len(self.foot.cells))


T0 = 0.0          # first second of what is being rendered (a Short starts mid-song)


class Card:
    """Opening and closing title: title words, a gold rule drawn from the centre, subtitle, channel line."""
    def __init__(self, t0, t1):
        self.t0, self.t1 = t0, t1
        ft = fitted(drawable(CFG["title"]), 132, MAXW + 200)
        self.title = Sprite([[(w, ft) for w in drawable(CFG["title"]).split()]], True, 0.7)
        sub = CFG.get("subtitle") or ""
        self.sub = Sprite([mixed(sub, 46, 40)], False, 0.25) if sub.strip() else None
        chan = (CFG.get("channel") or CHANNEL or "").strip()
        self.chan = Sprite([mixed(chan, 46, 40)], False, 0.25) if chan else None

    def draw(self, L, t, sc):
        if not (self.t0 - 0.2 <= t <= self.t1 + 1.2):
            return
        q = smooth((t - self.t1) / 1.1)
        st = []
        for k in range(len(self.title.cells)):
            p = ease((t - (self.t0 + k * 0.2)) / 1.0)
            st.append((p * (1 - q), 30 * (1 - p) - 30 * q, max(1 - p, 0.8 * q)))
        u = (t - (self.t0 + 1.4)) / 1.6
        draw_words(L, self.title, PANEL_X, PANEL_Y - 70, st, shimmer_band(self.title, u) if 0 < u < 1 else None)
        r = ease((t - (self.t0 + 1.2)) / 1.4) * (1 - q)
        if r > 0.005:
            half = int(300 * r); y = PANEL_Y + 28
            sl = (slice(y - 1, y + 2), slice(PANEL_X - half, PANEL_X + half))
            fade = np.abs(np.linspace(-1, 1, 2 * half, dtype=np.float32))
            a = (1 - fade ** 3)[None, :, None] * np.array([[0.4], [0.9], [0.4]], np.float32)[:, :, None] * (1 - q)
            L.c[sl] = L.c[sl] * (1 - a) + np.array([0.95, 0.76, 0.42], np.float32) * a
            L.a[sl] = L.a[sl] * (1 - a[..., 0]) + a[..., 0]
            L.touch(PANEL_X - half, y - 1, PANEL_X + half, y + 2)
            k = r * (1 - q)
            add_glint(L, sc.glint, PANEL_X - 60, y - 60, 0.7 * k)
        for spr, y, d0 in ((self.sub, PANEL_Y + 90, 2.0), (self.chan, PANEL_Y + 170, 2.6)):
            if spr is None:
                continue
            p = ease((t - (self.t0 + d0)) / 1.0)
            draw_words(L, spr, PANEL_X, y, [(p * (1 - q) * 0.92, 16 * (1 - p) - 20 * q, max(1 - p, 0.8 * q))] * len(spr.cells))


CHANNEL = ""


# ---------------------------------------------------------------- rendering
PICTURE_KEYS = ("background", "depth", "lights", "sky_stars", "mist", "motes", "visualizer", "camera", "praise", "panel", "short")
TEXT_KEYS = ("accent", "title", "subtitle", "cards", "panel", "font", "short")


def _stamp(files):
    def name(f):
        try:
            return paths.rel(f)
        except ValueError:          # on another drive
            return os.path.abspath(f)
    return [(name(f), os.path.getsize(f), int(os.path.getmtime(f))) for f in files]


def _key(*parts):
    return hashlib.sha1(json.dumps([VERSION, SIZE, FPS, D] + list(parts), ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]


def scene_key(p):
    """Changes when anything in the moving picture changes (not the lyrics or titles)."""
    files = [CFG["_bg"], p["_audio"]] + ([project.resolve_file(p, CFG["depth"])] if CFG.get("depth") else [])
    return _key({k: CFG.get(k) for k in PICTURE_KEYS}, _stamp(files), (p.get("colors") or {}).get("navy"))


def text_key(p):
    """Changes when the lyrics, their timing, the titles or the credits line change."""
    lines = [(l["text"], l["start"], l["end"]) for l in p["subtitles"]["lines"]]
    cr = brand.credits_cfg(p)
    return _key({k: CFG.get(k) for k in TEXT_KEYS}, _stamp([CFG["_font"]]), lines, CHANNEL, (p.get("channel") or {}).get("handle"),
                cr["items"] if cr else None)


def setup(p, size="16x9", t0=0.0):
    global CHANNEL, T0
    configure(p, size)
    CHANNEL = (p.get("channel") or {}).get("name", "")
    T0 = t0


def render_frames(name, a, b, size, scene_out, text_out, t0=0.0):
    """(one worker process) render frames a..b-1 of the picture into scene_out and/or the text layer into text_out ('-' = skip)."""
    p = project.load(name)
    setup(p, size, t0)
    want_pic, want_text = scene_out != "-", text_out != "-"
    sc = Scene(p, pic=want_pic, text=want_text)

    def enc(out, w, h, crf, pix):
        return subprocess.Popen([paths.ffmpeg(), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(FPS),
                                 "-i", "-", "-c:v", "libx264", "-preset", "medium" if pix == "yuv420p" else "fast", "-crf", str(crf),
                                 "-pix_fmt", pix, "-threads", "3", out], stdin=subprocess.PIPE)
    pp = enc(scene_out, W, H, 12, "yuv420p") if want_pic else None
    tp = enc(text_out, W, 2 * H, 8, "yuv444p") if want_text else None     # colour on top, coverage below
    stack = np.zeros((2 * H, W, 3), np.uint8)
    prev = None
    t_start = time.time()
    for i in range(a, b):
        if pp:
            pp.stdin.write(sc.picture(i).tobytes())
        if tp:
            L = sc.text_layer(i)
            if prev:                                   # only the part drawn on changes from frame to frame
                x0, y0, x1, y1 = prev
                stack[y0:y1, x0:x1] = 0; stack[H + y0:H + y1, x0:x1] = 0
            prev = L.box if L.used else None
            if prev:
                x0, y0, x1, y1 = prev
                stack[y0:y1, x0:x1] = np.clip(L.c[y0:y1, x0:x1] * 255 + 0.5, 0, 255).astype(np.uint8)
                stack[H + y0:H + y1, x0:x1] = np.clip(L.a[y0:y1, x0:x1] * 255 + 0.5, 0, 255).astype(np.uint8)[..., None]
            tp.stdin.write(stack.tobytes())
        if (i - a) % 480 == 0:
            print(f"  [{os.path.basename(scene_out if pp else text_out)}] {i - a}/{b - a} frames  {time.time() - t_start:.0f}s", flush=True)
    for pr, out in ((pp, scene_out), (tp, text_out)):
        if pr:
            pr.stdin.close()
            if pr.wait() != 0:
                raise SystemExit(f"encoding {out} failed")


def render_layers(p, a, b, targets, workers, t0=0.0):
    """Frames a..b-1 of the layers in targets ({'scene': path, 'text': path}), split over worker processes."""
    ldir = os.path.dirname(next(iter(targets.values())))
    os.makedirs(ldir, exist_ok=True)
    k = max(1, min(workers, (b - a) // 48 or 1))
    cuts = [a + (b - a) * j // k for j in range(k + 1)]
    parts = {kind: [os.path.join(ldir, f"{kind}_part{j}.mp4") for j in range(k)] for kind in targets}
    procs = [subprocess.Popen([sys.executable, "-m", "core.layouts.lyric_panel", p["_name"], "frames", str(cuts[j]), str(cuts[j + 1]), SIZE,
                               parts["scene"][j] if "scene" in parts else "-", parts["text"][j] if "text" in parts else "-", f"{t0:.4f}"],
                              cwd=paths.ROOT) for j in range(k)]
    if not all(pr.wait() == 0 for pr in procs):
        raise SystemExit("the layout render failed (see the messages above)")
    for kind, out in targets.items():
        lst = os.path.join(ldir, f"{kind}_parts.txt")
        open(lst, "w").write("".join(f"file '{os.path.basename(f)}'\n" for f in parts[kind]))
        render.run(["-f", "concat", "-safe", "0", "-i", paths.rel(lst), "-c", "copy", paths.rel(out)])
        for f in parts[kind]:
            os.remove(f)


def make_logo(p, path, size=118):
    """Corner logo, top right. A picture with real transparency is used as it is, anything else is cut round."""
    im = overlays.logo_image(project.resolve_file(p, p["overlays"]["logo"]["image"]), size)
    la = np.array(im)
    la[..., 3] = (la[..., 3] * 0.88).astype(np.uint8)
    lg = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    lg.alpha_composite(Image.fromarray(la), (W - im.width - 42, 34))
    lg.save(path)


def finish(p, scene, text, out, t0, t1, final=True, short=False):
    """Text layer, brand intro, grade, highlight glow, vignette, credits bar, logo, grain, fades, and the song."""
    bdir = os.path.dirname(scene)
    vig = project.resolve_file(p, CFG["vignette"]) if CFG.get("vignette") and not short else \
        brand.make_vignette(W, H, brand.navy(p), os.path.join(bdir, "vignette.png"))
    L = t1 - t0
    loop = lambda f: ["-loop", "1", "-framerate", str(FPS), "-t", f"{L:.3f}", "-i", paths.rel(f)]
    inputs = ["-i", paths.rel(scene), "-i", paths.rel(text)]
    fx = [f"[1:v]format=gbrp,split[ts1][ts2]", f"[ts1]crop={W}:{H}:0:0[tcol]", f"[ts2]crop={W}:{H}:0:{H},format=gray[talp]",
          "[tcol][talp]alphamerge[tl]", "[0:v]format=gbrp[pic]", "[pic][tl]overlay=format=gbrp:alpha=premultiplied[st]"]
    cur, nxt = "[st]", 2
    intro = None if short else brand.intro_cfg(p)
    if intro and t0 < intro["length"]:
        inputs += ["-ss", f"{t0:.3f}", "-i", paths.rel(intro["clip"])]
        fx.append(f"[{nxt}:v]scale={W}:{H},fps={FPS},format=yuva420p,fade=t=out:st={intro['length'] - intro['fade'] - t0:.3f}:d={intro['fade']}:alpha=1[intro]")
        fx.append(f"{cur}[intro]overlay=eof_action=pass[iv]")
        cur, nxt = "[iv]", nxt + 1
    fx.append(f"{cur}eq=contrast=1.03:saturation=1.03,format=gbrp,"
              "colorbalance=rs=-0.02:gs=-0.005:bs=0.04:rm=0.01:bm=-0.005:rh=0.035:gh=0.015:bh=-0.03,format=gbrp,split[g][h]")
    fx.append("[h]lutrgb=r='if(gt(val,210),(val-210)*4,0)':g='if(gt(val,210),(val-210)*4,0)':b='if(gt(val,210),(val-210)*4,0)',gblur=sigma=22,format=gbrp[hl]")
    fx.append("[g][hl]blend=all_mode=screen:all_opacity=0.24,format=gbrp[glow]")
    inputs += loop(vig)
    fx.append(f"[glow][{nxt}:v]overlay=format=gbrp[vig]")
    cur, nxt = "[vig]", nxt + 1
    cr = None if short else brand.credits_cfg(p)
    if cr:
        wins = [(a - t0, b - t0) for a, b in cr["show"] if b > t0 and a < t1]
        if wins:
            cpath = os.path.join(bdir, "credits.png")
            overlays.make_credits(p, W, H, False, cpath, cr["items"])
            inputs += loop(cpath)
            fx.append(f"[{nxt}:v]format=rgba,split={len(wins)}" + "".join(f"[c{j}]" for j in range(len(wins))) if len(wins) > 1 else f"[{nxt}:v]format=rgba[c0]")
            for j, (a, b) in enumerate(wins):
                fx.append(f"[c{j}]fade=t=in:st={a:.3f}:d=1.5:alpha=1,fade=t=out:st={b - 1.2:.3f}:d=1.2:alpha=1[cw{j}]")
                fx.append(f"{cur}[cw{j}]overlay=format=gbrp[cv{j}]")
                cur = f"[cv{j}]"
            nxt += 1
    logo = p["overlays"].get("logo")
    lpath = None
    if logo:
        lpath = os.path.join(bdir, "logo.png")
        make_logo(p, lpath)
        inputs += loop(lpath)
        lin = 0.6 if short else max(0.0, float(logo.get("in") or 0) - t0)
        fade = f",fade=t=in:st={lin:.3f}:d=2:alpha=1" if short or float(logo.get("in") or 0) >= t0 else ""   # already on screen when this part starts
        fx.append(f"[{nxt}:v]format=rgba{fade}[lg]")
        fx.append(f"{cur}[lg]overlay=format=gbrp[lgv]")
        cur, nxt = "[lgv]", nxt + 1
    tail = f"{cur}format=yuv420p,noise=c0s=5:c0f=t+u"
    fade_in = 0.5 if short else (1.0 if not intro and t0 < 1 else 0.0)
    fade_out = 1.2 if short else (1.8 if t1 > D - 1.8 else 0.0)
    if fade_in:
        tail += f",fade=t=in:st=0:d={fade_in}"
    if fade_out:
        tail += f",fade=t=out:st={L - fade_out:.3f}:d={fade_out}"
    fx.append(tail + "[look]")
    inputs += ["-ss", f"{t0:.3f}", "-t", f"{L:.3f}", "-i", paths.rel(p["_audio"])]
    script = os.path.join(bdir, "finish_filter.txt")
    open(script, "w", encoding="utf-8").write(";\n".join(fx))
    enc = ["-c:v", "libx264", "-threads", "8", "-preset", "slow", "-crf", "15"] if final else ["-c:v", "libx264", "-preset", "faster", "-crf", "18"]
    afx = ["-af", f"afade=t=in:st=0:d=0.4,afade=t=out:st={L - 1.5:.3f}:d=1.5"] if short else []
    part = out + ".part.mp4"
    render.run(inputs + ["-/filter_complex", paths.rel(script), "-map", "[look]", "-map", f"{nxt}:a", "-frames:v", str(round(L * FPS))]
               + enc + ["-pix_fmt", "yuv420p"] + render.COLOR_TAGS + ["-c:a", "aac", "-b:a", "320k"] + afx + ["-movflags", "+faststart", paths.rel(part)])
    out = render.publish(part, out)
    m_extra = {"logo_png": lpath, "logo_in": (lin if logo else None)}
    render.write_manifest(out, dict(p, duration=L), W, H, layout="lyric-panel", range=[t0, t1], fade_in=fade_in, fade_out=fade_out, **m_extra)
    if t0 > 0:   # a part of the song: the manifest's audio check must compare with the same part
        m = json.load(open(os.path.splitext(out)[0] + ".qc.json", encoding="utf-8"))
        m["audio_offset"] = t0
        json.dump(m, open(os.path.splitext(out)[0] + ".qc.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return out


def short_window(p):
    """The part of the song for the 9:16 Short: given in layout.short.from/to, else the 30-60 s with the most chorus (accent) lines."""
    sh = CFG["short"]
    if sh.get("from") is not None and sh.get("to") is not None:
        return float(sh["from"]), float(sh["to"])
    lo, hi = (float(x) for x in sh.get("length", [30, 60]))
    lines = sorted((l for l in p["subtitles"]["lines"] if float(l["end"]) > float(l["start"]) and l["text"].strip()), key=lambda l: float(l["start"]))
    if not lines:
        return 0.0, min(D, lo)
    acc = [a for a in CFG.get("accent") or [] if a]
    is_acc = lambda l: any(a in l["text"] for a in acc)
    best = None
    for l in lines:
        a = max(0.0, float(l["start"]) - 1.0)
        ends = [float(x["end"]) for x in lines if float(x["start"]) >= a and float(x["end"]) <= a + hi - 1.2]
        if not ends:
            continue
        b = min(D, max(max(ends) + 1.2, a + lo))
        inside = [x for x in lines if float(x["start"]) >= a and float(x["end"]) <= b]
        score = (sum(map(is_acc, inside)), len(inside), -a)
        if best is None or score > best[0]:
            best = (score, a, b)
    return (best[1], best[2]) if best else (0.0, min(D, hi))


def _cached(path, want):
    return os.path.exists(path) and os.path.exists(path + ".key") and open(path + ".key").read() == want


def build(p, size_name="16x9", variant="full", preview=False, t_from=None, t_to=None):
    """Render the whole video (or the part t_from..t_to). 9:16 = the Short. Preview = 40 s around the first lyric line."""
    if size_name not in ("16x9", "9x16"):
        return None
    t_start = time.time()
    short = size_name == "9x16"
    setup(p, size_name)
    if short and t_from is None:
        t_from, t_to = short_window(p)
    elif preview and t_from is None:
        first = min((float(l["start"]) for l in p["subtitles"]["lines"]), default=0.0)
        t_from, t_to = max(0.0, first - 5), min(D, first + 35)
    t0 = max(0.0, float(t_from or 0.0))
    t1 = min(D, float(t_to)) if t_to is not None else D
    a, b = round(t0 * FPS), round(t1 * FPS)
    t0, t1 = a / FPS, b / FPS
    setup(p, size_name, t0)
    whole = a == 0 and b == N and not short
    print(f"{p['_name']} lyric-panel {size_name}: {'whole song' if whole else f'{t0:.1f}-{t1:.1f}s'}, {b - a} frames")
    depth_path(p)
    if CFG.get("visualizer"):
        bands_path(p)
    ldir = os.path.join(p["_dir"], "build", "layout" + ("_short" if short else ""))
    os.makedirs(ldir, exist_ok=True)
    tag = "scene" if whole else "range"
    scene, text = os.path.join(ldir, f"{tag}.mp4"), os.path.join(ldir, f"{tag}_text.mp4")
    want = {"scene": f"{scene_key(p)}|{a}|{b}", "text": f"{text_key(p)}|{a}|{b}|{t0:.4f}"}
    need = {k: f for k, f in (("scene", scene), ("text", text)) if not _cached(f, want[k])}
    for k in ("scene", "text"):
        if k not in need:
            print(f"  {'picture' if k == 'scene' else 'text layer'} unchanged since the last build: reusing it")
    if need:
        for f in need.values():
            if os.path.exists(f + ".key"):
                os.remove(f + ".key")
        render_layers(p, a, b, need, int(CFG.get("workers", 4)), t0)
        for k, f in need.items():
            open(f + ".key", "w").write(want[k])
    exp = os.path.join(paths.EXPORTS, p["_name"])
    os.makedirs(exp, exist_ok=True)
    if short:
        out = os.path.join(exp, f"{p['_name']}_9x16_short.mp4")
    elif whole:
        out = render.output_path(p, "16x9", "full", False)
    else:
        out = os.path.join(exp, f"{p['_name']}_16x9_{t0:.0f}-{t1:.0f}s.mp4")
    out = finish(p, scene, text, out, t0, t1, final=whole or short, short=short)
    if whole:
        overlays.write_srt(p, os.path.join(exp, f"{p['_name']}.srt"))
    print(f"  wrote {paths.rel(out)}  ({time.time() - t_start:.0f}s)")
    return out


def stills(p, times, outdir, size="16x9"):
    setup(p, size)
    depth_path(p)
    if CFG.get("visualizer"):
        bands_path(p)
    sc = Scene(p)
    os.makedirs(outdir, exist_ok=True)
    res = []
    for t in times:
        f = os.path.join(outdir, f"{float(t):07.2f}.png")
        Image.fromarray(sc.frame(round(float(t) * FPS))).save(f)
        res.append(f)
    return res


# ---------------------------------------------------------------- one frame for the editor's preview
_LIVE = {"key": None, "scene": None}
_LOCK = __import__("threading").Lock()


def preview_frame(p, t, size="16x9", width=960):
    """JPEG bytes of the real look at second t (picture and text, before the finishing grade). The scene is kept between calls."""
    import io
    with _LOCK:
        setup(p, size)
        key = (p["_name"], size, scene_key(p), text_key(p))
        if _LIVE["key"] != key:
            depth_path(p)
            if CFG.get("visualizer"):
                bands_path(p)
            _LIVE["scene"], _LIVE["key"] = Scene(p), key
        img = _LIVE["scene"].frame(min(N - 1, max(0, round(float(t) * FPS))))
    im = Image.fromarray(img)
    im = im.resize((width, round(width * H / W)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=85)
    return buf.getvalue()


if __name__ == "__main__":
    name, cmd = sys.argv[1], sys.argv[2]
    if cmd == "frames":
        render_frames(name, int(sys.argv[3]), int(sys.argv[4]), sys.argv[5], sys.argv[6], sys.argv[7], float(sys.argv[8]))
    elif cmd == "stills":
        print("\n".join(stills(project.load(name), sys.argv[4:], sys.argv[3])))
