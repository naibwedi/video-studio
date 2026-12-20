"""The channel's brand kit (library/brand/brand.json): logo, intro clip, colours, fonts and the credits bar.

project.load() starts every project from these values, so a new song is branded without copying anything.
A project overrides any part in its own project.json, or ignores the kit with "brand": false.
"""
import json, os
from . import paths

PATH = os.path.join(paths.LIBRARY, "brand", "brand.json")


def load():
    if not os.path.exists(PATH):
        return {}
    return json.load(open(PATH, encoding="utf-8"))


def defaults(b=None):
    """The part of the kit that becomes project defaults (same shape as project.json)."""
    b = load() if b is None else b
    out = {}
    if b.get("channel"):
        out["channel"] = b["channel"]
    if b.get("logo"):
        out["overlays"] = {"logo": b["logo"]}
    if b.get("intro"):
        out["intro_clip"] = b["intro"]
    if b.get("credits"):
        out["credits_items"] = b["credits"]
    if b.get("fonts", {}).get("lyrics"):
        out["brand_font"] = b["fonts"]["lyrics"]
    if b.get("colors"):
        out["colors"] = b["colors"]
    lk = b.get("look") or {}
    if lk.get("grade"):
        out["grade"] = lk["grade"]
    if lk.get("highlight_glow"):
        out["look"] = {"highlight_glow": lk["highlight_glow"]}
    return out


def navy(p):
    return hex_rgb((p.get("colors") or {}).get("navy", "#060D26"))


def make_vignette(W, H, rgb, path):
    """Edge vignette in a colour (the brand navy), as a transparent PNG laid over the picture."""
    import numpy as np
    from PIL import Image
    y, x = np.mgrid[0:H, 0:W].astype("f")
    d = np.sqrt(((x - W / 2) / (W / 2)) ** 2 + ((y - H * 0.4815) / (H * 0.5556)) ** 2)
    t = np.clip((d - 0.52) / 0.78, 0, 1)
    a = (t * t * (3 - 2 * t)) * 0.66
    rgba = np.zeros((H, W, 4), "u1")
    rgba[..., :3] = rgb[:3]
    rgba[..., 3] = (a * 255).astype("u1")
    Image.fromarray(rgba, "RGBA").save(path)
    return path


def highlight_glow(src, dst, amount, tag="hg"):
    """ffmpeg filter text: a soft glow on the brightest parts (screen-blended), from label src to label dst."""
    lut = "'if(gt(val,208),(val-208)*4,0)'"
    return (f"{src}format=gbrp,split[{tag}a][{tag}b];[{tag}b]lutrgb=r={lut}:g={lut}:b={lut},gblur=sigma=22,format=gbrp[{tag}c];"
            f"[{tag}a][{tag}c]blend=all_mode=screen:all_opacity={float(amount):.2f},format=yuv420p{dst}")


def hex_rgb(h, alpha=255):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), alpha)


def intro_cfg(p):
    """{'clip': abs path, 'length': s, 'fade': s} when this project shows the brand intro, else None."""
    on = p.get("intro")
    if not on:
        return None
    cfg = dict(p.get("intro_clip") or {})
    if isinstance(on, dict):
        cfg.update(on)
    clip = cfg.get("clip")
    for base in (p["_dir"], paths.ROOT):
        if clip and os.path.exists(os.path.join(base, clip)):
            cfg["clip"] = os.path.abspath(os.path.join(base, clip))
            cfg.setdefault("length", 6.5)
            cfg.setdefault("fade", 0.9)
            return cfg
    print(f"  note: intro clip {clip} not found, so the intro is skipped")
    return None


def credits_cfg(p):
    """{'items': [[role, name], ...], 'show': [[a, b], ...]} when this project shows the credits bar, else None.
    "credits": true uses the kit's roles; "credits": {"items": [...], "show": [[a, b]]} sets them. Empty names are left out."""
    c = p.get("credits")
    if not c:
        return None
    c = {} if c is True else dict(c)
    items = [list(x) for x in (c.get("items") or p.get("credits_items") or []) if len(x) == 2 and str(x[1]).strip()]
    if not items:
        return None
    show = c.get("show") or auto_windows(p)
    return {"items": items, "show": [[float(a), float(b)] for a, b in show]}


def auto_windows(p):
    """When to show the credits bar: in the instrumental opening and closing, where no lyric is on screen
    (the bar sits where bottom subtitles go). Falls back to a short window after the intro."""
    dur = p["duration"]
    start = (intro_cfg(p) or {}).get("length", 0) + 3.0
    lines = [l for l in p["subtitles"]["lines"] if float(l["end"]) > float(l["start"])]
    first = min((float(l["start"]) for l in lines), default=dur)
    last = max((float(l["end"]) for l in lines), default=0.0)
    wins = []
    if first - 0.8 - start >= 6:
        wins.append([start, min(start + 20, first - 0.8)])
    a, b = max(last + 1.0, dur - 26), dur - 2.5
    if b - a >= 6:
        wins.append([a, b])
    return wins or [[start, start + 10]]
