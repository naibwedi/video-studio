"""Creative effects for the render: a colour look and a camera move per shot, glow, drifting light dust, light flashes on cuts, and a soft pulse on the beat.

Everything is plain ffmpeg (no extra install). The look, the move and the glow belong to a shot (they are rendered into its cached segment);
dust, flashes and the beat pulse are applied once over the finished video.
"""
import os, subprocess
from . import paths

# name -> (label, ffmpeg filters applied after the base grade)
LOOKS = {
    "warm": ("Warm gold", "colorbalance=rs=0.06:gs=0.01:bs=-0.07:rm=0.05:bm=-0.05:rh=0.07:bh=-0.08,eq=saturation=1.08:contrast=1.04"),
    "night": ("Night blue", "colorbalance=rs=-0.06:bs=0.10:rm=-0.04:bm=0.08:bh=0.05,eq=brightness=-0.05:saturation=0.9:contrast=1.08"),
    "film": ("Faded film", "eq=saturation=0.78:contrast=0.92:brightness=0.02,curves=all='0/0.06 0.5/0.5 1/0.94',colorbalance=rs=0.03:bs=-0.03,noise=alls=6:allf=t+u"),
    "mono": ("Black and white", "hue=s=0,eq=contrast=1.15:brightness=-0.02,colorbalance=rm=0.03:bm=-0.03"),
    "dramatic": ("Deep contrast", "eq=contrast=1.22:saturation=1.05:brightness=-0.03,vignette=PI/4"),
    "cinema": ("Cinema teal and orange", "colorbalance=rs=-0.08:gs=-0.02:bs=0.08:rh=0.10:bh=-0.08,eq=contrast=1.12:saturation=1.12,vignette=PI/5"),
    "golden": ("Golden hour", "colorbalance=rs=0.09:gs=0.03:bs=-0.10:rm=0.08:bm=-0.08:rh=0.10:bh=-0.10,eq=saturation=1.2:contrast=1.06:brightness=0.02"),
    "heaven": ("Heavenly light", "eq=brightness=0.06:contrast=0.94:saturation=0.95,colorbalance=rh=0.05:gh=0.04:bh=0.01,curves=all='0/0.05 1/1'"),
    "ember": ("Ember red", "colorbalance=rs=0.10:rm=0.08:bs=-0.10:bm=-0.06,eq=saturation=1.1:contrast=1.15:brightness=-0.04,vignette=PI/4"),
    "sepia": ("Old sepia", "colorchannelmixer=.393:.769:.189:0:.349:.686:.168:0:.272:.534:.131,eq=contrast=1.05"),
    "vivid": ("Vivid colour", "eq=saturation=1.4:contrast=1.08"),
    "dreamy": ("Dreamy soft", "eq=brightness=0.04:saturation=0.92:contrast=0.9,gblur=sigma=1.4,curves=all='0/0.08 1/0.97'"),
    "dawn": ("Soft dawn", "colorbalance=rs=0.05:gs=-0.01:bs=-0.03:rh=0.08:gh=0.03:bh=-0.05,eq=saturation=1.1:brightness=0.025:contrast=0.98"),
}
MOVES = {"in": "Slow push in", "out": "Slow pull out", "left": "Drift left", "right": "Drift right", "up": "Rise", "still": "Hold still", "diag": "Drift diagonal", "breathe": "Breathing zoom", "sway": "Gentle sway"}
DEFAULT_FX = {"glow": 0.0, "dust": False, "pulse": 0.0, "flash": [], "glints": []}


def clean(fx):
    """Validate the project-wide effects: glow 0..1 (soft bloom), dust on/off, pulse 0..0.12 (beat pulse), flash = times (seconds) of light flashes."""
    out = dict(DEFAULT_FX)
    fx = fx if isinstance(fx, dict) else {}
    try:
        out["glow"] = round(min(1.0, max(0.0, float(fx.get("glow", 0)))), 2)
        out["pulse"] = round(min(0.12, max(0.0, float(fx.get("pulse", 0)))), 3)
    except (TypeError, ValueError):
        pass
    d = fx.get("dust")
    if isinstance(d, list):      # dust only in these windows: [[from, to], ...]
        out["dust"] = [[round(float(a), 2), round(float(b), 2)] for a, b in d if float(b) > float(a)][:20] or False
    else:
        out["dust"] = bool(d)
    g = fx.get("glints")
    out["glints"] = "sections" if g == "sections" else sorted({round(float(t), 2) for t in (g if isinstance(g, list) else [])})[:60]
    fl = []
    for t in fx.get("flash") or []:
        try:
            fl.append(round(float(t), 2))
        except (TypeError, ValueError):
            pass
    out["flash"] = sorted(set(fl))[:60]
    return out


def look_filter(name):
    return LOOKS[name][1] if name in LOOKS else ""


def glow_filter(amount):
    """Bloom: a blurred, brightened copy laid over the picture with 'screen' blending."""
    if not amount:
        return ""
    return (f"format=gbrp,split[ga][gb];[gb]gblur=sigma=26,eq=brightness=-0.10:contrast=1.2[gc];"
            f"[ga][gc]blend=all_mode=screen:all_opacity={0.18 + 0.45 * amount:.2f}")


def move_filter(move, W, H, L):
    """Camera move over a 16:9 shot of L seconds. None -> the older slow drift."""
    if move == "still":
        return f"scale={W}:{H}:flags=lanczos:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1"
    if move == "breathe":
        k = "(1.06+0.05*sin(2*PI*t/%.3f))" % L
        return (f"scale={W}:{H}:flags=lanczos:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,"
                f"scale=w='trunc({W}*{k}/2)*2':h='trunc({H}*{k}/2)*2':eval=frame:flags=bicubic,crop={W}:{H}")
    if move in ("diag", "sway"):
        sx, sy = int(W * 1.12) // 2 * 2, int(H * 1.12) // 2 * 2
        x = f"(iw-ow)*(t/{L:.3f})" if move == "diag" else f"(iw-ow)/2*(1+sin(2*PI*t/{L:.3f}))"
        y = f"(ih-oh)*(t/{L:.3f})" if move == "diag" else "(ih-oh)/2"
        return f"scale={sx}:{sy}:flags=lanczos:force_original_aspect_ratio=increase,setsar=1,crop={W}:{H}:x='{x}':y='{y}'"
    if move in ("in", "out"):
        k = "(1+0.13*t/%.3f)" % L if move == "in" else "(1.13-0.13*t/%.3f)" % L
        return (f"scale={W}:{H}:flags=lanczos:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,"
                f"scale=w='trunc({W}*{k}/2)*2':h='trunc({H}*{k}/2)*2':eval=frame:flags=bicubic,crop={W}:{H}")
    if move in ("left", "right", "up"):
        sx, sy = int(W * 1.10) // 2 * 2, int(H * 1.10) // 2 * 2
        x = {"left": f"(iw-ow)*(1-t/{L:.3f})", "right": f"(iw-ow)*(t/{L:.3f})", "up": "(iw-ow)/2"}[move]
        y = f"(ih-oh)*(1-t/{L:.3f})" if move == "up" else "(ih-oh)/2"
        return f"scale={sx}:{sy}:flags=lanczos:force_original_aspect_ratio=increase,setsar=1,crop={W}:{H}:x='{x}':y='{y}'"
    return None


def light_expr(flashes, beats, pulse):
    """An ffmpeg `eq` brightness expression: a quick warm flash at each flash time and a faint pulse on each beat."""
    # max(t-x,0) keeps the exponent <= 0: exp() of a large positive number overflows to infinity, and infinity * 0 is NaN (a black frame)
    terms = [f"between(t,{t:.2f},{t + 0.7:.2f})*0.17*exp(-8*max(t-{t:.2f},0))" for t in flashes]
    if pulse:
        terms += [f"between(t,{b:.2f},{b + 0.4:.2f})*{pulse:.3f}*exp(-10*max(t-{b:.2f},0))" for b in beats]
    return "+".join(terms)


def dust_video(W, H, fps, seconds=12):
    """A looping clip of slow, soft, golden light specks on black (made once and cached). Blend it over the video with 'screen'."""
    import numpy as np
    from PIL import Image, ImageFilter
    out = os.path.join(paths.CACHE, "fx", f"dust_{W}x{H}_{fps}.mp4")
    if os.path.exists(out):
        return out
    os.makedirs(os.path.dirname(out), exist_ok=True)
    rng = np.random.default_rng(7)
    n = 46
    sprites, parts = {}, []
    for i in range(n):
        r = int(H * rng.uniform(0.004, 0.017))
        big = i % 9 == 0
        if big:
            r = int(H * rng.uniform(0.02, 0.035))
        parts.append(dict(x=rng.uniform(0, W), y=rng.uniform(0, H), r=max(2, r), a=rng.uniform(0.35, 0.95) * (0.55 if big else 1),
                          vy=(2 if big else 1), wob=int(rng.integers(1, 4)), ph=rng.uniform(0, 6.28), amp=rng.uniform(0.01, 0.04) * W, tw=int(rng.integers(1, 4))))
    for pt in parts:
        s = pt["r"] * 4
        yy, xx = np.mgrid[:s, :s]
        d = np.sqrt((xx - s / 2) ** 2 + (yy - s / 2) ** 2) / (pt["r"])
        sprites[id(pt)] = np.clip(1.0 - d, 0, 1) ** 1.6
    frames = int(seconds * fps)
    cmd = [paths.ffmpeg(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
           "-c:v", "libx264", "-crf", "16", "-preset", "veryfast", "-pix_fmt", "yuv420p", out + ".tmp.mp4"]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    colour = np.array([255, 226, 160], dtype=np.float32)
    for f in range(frames):
        ph = f / frames
        canvas = np.zeros((H, W, 3), dtype=np.float32)
        for pt in parts:
            x = (pt["x"] + pt["amp"] * np.sin(2 * np.pi * pt["wob"] * ph + pt["ph"])) % W
            y = (pt["y"] - pt["vy"] * H * ph) % H
            tw = 0.65 + 0.35 * np.sin(2 * np.pi * pt["tw"] * ph + pt["ph"])
            sp = sprites[id(pt)] * pt["a"] * tw
            s = sp.shape[0]
            x0, y0 = int(x - s / 2), int(y - s / 2)
            for ox in (0, -W, W) if x0 < 0 or x0 + s > W else (0,):
                for oy in (0, -H, H) if y0 < 0 or y0 + s > H else (0,):
                    xa, ya = x0 + ox, y0 + oy
                    xs, ys = max(0, -xa), max(0, -ya)
                    xe, ye = min(s, W - xa), min(s, H - ya)
                    if xe > xs and ye > ys:
                        canvas[ya + ys:ya + ye, xa + xs:xa + xe] += sp[ys:ye, xs:xe, None] * colour
        pr.stdin.write(np.clip(canvas, 0, 255).astype(np.uint8).tobytes())
    pr.stdin.close()
    pr.wait()
    os.replace(out + ".tmp.mp4", out)
    return out


def glint_times(p):
    """When the gold star glints play: the project's list, or "sections" = where each sung section starts (as the YouTube chapters)."""
    g = (p.get("fx") or {}).get("glints")
    if g == "sections":
        if p.get("chapters"):
            return [float(t) for t, _ in p["chapters"] if float(t) > 1]
        from .textstyle import lyric_windows
        return [a for a, _ in lyric_windows(p["subtitles"]["lines"], gap=3.5)][1:]     # each sung section after the first
    return [float(t) for t in g or []]


def glint_clip(W, H, fps):
    """A 1.1 s gold star glint (a streak sweeping across, a vertical ray, a soft flash) as a transparent clip, made once and cached."""
    import numpy as np
    out = os.path.join(paths.CACHE, "fx", f"glint_{W}x{H}_{fps}.mov")
    if os.path.exists(out):
        return out
    os.makedirs(os.path.dirname(out), exist_ok=True)
    gold = np.array([1.0, 0.80, 0.50], np.float32)
    xs, ys = np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32)
    n = round(1.1 * fps)
    pr = subprocess.Popen([paths.ffmpeg(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
                           "-c:v", "qtrle", out + ".tmp.mov"], stdin=subprocess.PIPE)
    for f in range(n):
        u = (f + 0.5) / n * 2 - 1                      # -1 .. 1 across the clip (the cut is in the middle)
        peak = float(np.exp(-(u * 2.2) ** 2))
        cx, cy = W * (0.5 + 0.42 * u), H * 0.36
        streak = np.exp(-((ys[:, None] - cy) / (3.2 * H / 540)) ** 2) * np.exp(-((xs[None] - cx) / (W * 0.33)) ** 2)
        vert = np.exp(-((xs[None] - cx) / (3.0 * W / 960)) ** 2) * np.exp(-((ys[:, None] - cy) / (H * 0.16)) ** 2)
        glow = np.exp(-(((xs[None] - cx) / (70 * W / 960)) ** 2 + ((ys[:, None] - cy) / (70 * H / 540)) ** 2))
        light = np.clip((streak * 0.9 + vert * 0.7 + glow * 0.8) * peak + 0.16 * peak, 0, 1)
        rgba = np.empty((H, W, 4), np.uint8)
        rgba[..., :3] = (gold * 255).astype(np.uint8)
        rgba[..., 3] = (light * 255).astype(np.uint8)
        pr.stdin.write(rgba.tobytes())
    pr.stdin.close()
    pr.wait()
    os.replace(out + ".tmp.mov", out)
    return out
