"""Subtitles (.srt/.ass) and the picture overlays: corner logo, title card, end card."""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from . import brand, fonts, paths, textstyle

GOLD = (233, 190, 92, 255)
CREAM = (245, 235, 208, 255)


def ts(sec, srt=True):
    h, m, s = int(sec // 3600), int(sec % 3600 // 60), sec % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}".replace(".", ",") if srt else f"{h}:{m:02d}:{s:05.2f}"


def write_srt(p, path):
    lines, pad = p["subtitles"]["lines"], p["subtitles"]["pad"]
    open(path, "w", encoding="utf-8").write("\n".join(
        f"{i}\n{ts(l['start'] + pad)} --> {ts(l['end'] - pad)}\n{l['text']}\n" for i, l in enumerate(lines, 1)))


def write_ass(p, size_name, W, H, path):
    sub = p["subtitles"]
    st = textstyle.clean(sub.get("style"))
    pad = sub["pad"]
    fs = round(sub["size"][size_name] * st["scale"])
    align, mv = {"bottom": (2, sub["margin_v"][size_name]), "middle": (5, 0), "top": (8, int(H * 0.08))}[st["position"]]
    kara = st["karaoke"]
    # in ASS the "primary" colour is what a karaoke word turns INTO and "secondary" is what it starts as
    prim, sec = (st["active"], st["color"]) if kara else (st["color"], st["color"])
    ass = ["[Script Info]\nScriptType: v4.00+\nPlayResX: %d\nPlayResY: %d\nWrapStyle: 2\n" % (W, H),
           "[V4+ Styles]\nFormat: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,"
           "Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding",
           f"Style: Lyric,{fonts.family(st['font'])},{fs},{textstyle.ass_colour(prim)},{textstyle.ass_colour(sec)},{textstyle.ass_colour(st['outline_color'])},&H80000000,"
           f"{-1 if fonts.bold(st['font']) else 0},0,0,0,100,100,0,0,1,{st['outline']:g},1,{align},60,60,{mv},1\n",
           "[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text"]
    pop = "\\fscx90\\fscy90\\t(0,450,\\fscx100\\fscy100)" if st["reveal"] else ""
    cx, cy = W // 2, {"bottom": H - mv, "middle": H // 2, "top": int(H * 0.08)}[st["position"]]

    def motion(l, halo=False):
        m, ms = st["motion"], int((l["end"] - l["start"] - 2 * pad) * 1000)
        if m == "rise":
            return f"\\move({cx},{cy + int(H * 0.03)},{cx},{cy},0,550)"
        if m == "slide":
            return f"\\move({cx + int(W * 0.12)},{cy},{cx},{cy},0,550)"
        if m == "zoom":
            return "\\fscx65\\fscy65\\t(0,650,\\fscx100\\fscy100)"
        if m == "drift":
            return f"\\t(0,{max(ms, 500)},\\fscx108\\fscy108)"
        if m == "blur" and not halo:
            return "\\blur22\\t(0,700,\\blur0)"
        return ""

    acc = textstyle.accent_words(p, st) if st["accent"] or st["preset"] == "prayer" else []
    gold = "{\\c%s\\fscx108\\fscy108}" % textstyle.ass_colour(st["active"])

    def body(l):
        t = textstyle.karaoke_text(l["text"], l["start"], l["end"], pad) if kara else l["text"]
        t = textstyle.break_text(t, l["text"]) if st["split"] else t
        return (gold + t) if not kara and any(a in l["text"] for a in acc) else t

    def plain(l):
        return textstyle.break_text(l["text"], l["text"]) if st["split"] else l["text"]

    if st["glow"]:        # a soft coloured halo under the text (the same words, blurred and tinted, on the layer below)
        halo = textstyle.ass_colour(st["active"] if kara else st["color"])
        ass += [f"Dialogue: 0,{ts(l['start'] + pad, False)},{ts(l['end'] - pad, False)},Lyric,,0,0,0,,{{\\fad(250,250){pop}{motion(l, True)}\\1a&HFF&\\bord{max(8, st['outline'] * 2.4):g}\\blur9\\3c{halo}\\3a&H55&}}" + plain(l)
                for l in sub["lines"]]
    ass += [f"Dialogue: 1,{ts(l['start'] + pad, False)},{ts(l['end'] - pad, False)},Lyric,,0,0,0,,{{\\fad(250,250){pop}{motion(l)}}}" + body(l) for l in sub["lines"]]
    open(path, "w", encoding="utf-8").write("\n".join(ass))


def font(size, bold=True, serif=False):
    name = "georgia.ttf" if serif else ("ebrimabd.ttf" if bold else "ebrima.ttf")
    try:
        return ImageFont.truetype(os.path.join(paths.FONTS_DIR, name), size)
    except OSError:
        return ImageFont.load_default()


def card_font(cfg, size, bold=True, serif=False):
    """Font of a title / end card: the one picked in the card's "font" (see core/fonts.py), else the usual Ebrima / Georgia."""
    fid = cfg.get("font")
    if fid in fonts.FONTS and fonts.FONTS[fid][1]:
        try:
            return ImageFont.truetype(os.path.join(fonts.LIB, fonts.FONTS[fid][1]), size)
        except OSError:
            pass
    return font(size, bold, serif)


def round_logo(path, size):
    logo = Image.open(path).convert("RGB").resize((size, size), Image.LANCZOS)
    mask = Image.new("L", (size * 4, size * 4), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size * 4 - 1, size * 4 - 1), fill=255)
    logo.putalpha(mask.resize((size, size), Image.LANCZOS))
    return logo


def centered(d, W, y, text, f, fill):
    x = (W - d.textlength(text, font=f)) / 2
    d.text((x + 3, y + 3), text, font=f, fill=(0, 0, 0, 200))
    d.text((x, y), text, font=f, fill=fill)


def make_logo(p, W, H, vertical, path):
    cfg = p["overlays"]["logo"]
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    size = 150 if vertical else 130
    lg = round_logo(paths_file(p, cfg["image"]), size)
    lg.putalpha(lg.getchannel("A").point(lambda v: int(v * 0.78)))
    img.alpha_composite(lg, (45, 140) if vertical else (W - size - 45, 38))
    img.save(path)


def make_title(p, W, H, vertical, path):
    """Title card: the round channel logo, the song title and the channel name on a soft dark band."""
    cfg = p["overlays"]["title_card"]
    ls = 300 if vertical else 250
    top = int(H * (0.14 if vertical else 0.12))
    ty = top + ls + 35
    band = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(band).rectangle((0, top - 30, W, ty + 250), fill=(0, 0, 0, 120))
    img = band
    img.alpha_composite(round_logo(paths_file(p, cfg.get("logo", p["overlays"]["logo"]["image"])), ls), ((W - ls) // 2, top))
    d = ImageDraw.Draw(img)
    centered(d, W, ty, cfg["text"], card_font(cfg, 130 if vertical else 150), GOLD)
    if cfg.get("subtitle"):
        centered(d, W, ty + (170 if vertical else 190), cfg["subtitle"], card_font(cfg, 42 if vertical else 46), CREAM)
    img.save(path)


def make_end(p, W, H, vertical, path):
    cfg = p["overlays"]["end_card"]
    img = Image.new("RGBA", (W, H), (0, 0, 0, 110))
    d = ImageDraw.Draw(img)
    ls = 300 if vertical else 240
    top = int(H * (0.25 if vertical else 0.16))
    img.alpha_composite(round_logo(paths_file(p, cfg.get("logo", p["overlays"]["logo"]["image"])), ls), ((W - ls) // 2, top))
    y0 = top + ls + 40
    centered(d, W, y0, cfg["title"], card_font(cfg, 96 if vertical else 90), GOLD)
    centered(d, W, y0 + 130, cfg["handle"], card_font(cfg, 54 if vertical else 50), GOLD)
    if cfg.get("tagline"):
        centered(d, W, y0 + 210, cfg["tagline"], font(36 if vertical else 34, serif=True), (245, 232, 200, 255))
    img.save(path)


def paths_file(p, ref):
    for base in (p["_dir"], paths.ROOT):
        cand = os.path.join(base, ref)
        if os.path.exists(cand):
            return cand
    raise FileNotFoundError(ref)


def make_credits(p, W, H, vertical, path, items=None):
    """Credits bar: a soft navy band at the bottom with each role (gold, italic) above its name (cream).
    16:9 puts all credits in one row; 9:16 uses two columns."""
    items = items or brand.credits_cfg(p)["items"]
    col = p.get("colors") or {}
    gold = brand.hex_rgb(col.get("gold", "#F0C476"))
    cream = (250, 242, 222, 255)
    navy = brand.hex_rgb(col.get("navy", "#060C1E"))
    per_row = 2 if vertical else len(items)
    rows = (len(items) + per_row - 1) // per_row
    row_h = 92 if vertical else 80
    bottom = H - (230 if vertical else 11)
    top = bottom - rows * row_h
    band = np.zeros((H, W, 4), np.uint8)
    y = np.arange(H)[:, None]
    a = np.clip((y - (top - 59)) / 150, 0, 1) ** 1.5 * 175
    if vertical:
        a = a * np.clip((bottom + 160 - y) / 120, 0, 1)
    band[..., 0], band[..., 1], band[..., 2] = navy[:3]
    band[..., 3] = np.broadcast_to(a.astype(np.uint8), (H, W))
    im = Image.fromarray(band, "RGBA")
    d = ImageDraw.Draw(im)
    role_f = font(30 if vertical else 22, serif=True)
    try:
        role_f = ImageFont.truetype(os.path.join(paths.FONTS_DIR, "georgiai.ttf"), 30 if vertical else 22)
    except OSError:
        pass
    name_f = font(36 if vertical else 28, serif=True)
    for k, (r, v) in enumerate(items):
        row, c = divmod(k, per_row)
        n = min(per_row, len(items) - row * per_row)
        x = W * (c + 0.5) / n
        yc = top + row * row_h + row_h / 2
        d.text((x, yc - 17), str(r), font=role_f, fill=gold, anchor="mm")
        d.text((x, yc + 17), str(v), font=name_f, fill=cream, anchor="mm")
        if c:
            xs = W * c / n
            d.line([(xs, yc - 23), (xs, yc + 23)], fill=gold[:3] + (90,), width=1)
    im.save(path)


def logo_image(src, size):
    """The logo at a height of size px: a picture with real transparency as it is, anything else cut round."""
    im = Image.open(src)
    if im.mode in ("RGBA", "LA", "P") and im.convert("RGBA").getchannel("A").getextrema()[0] < 250:
        im = im.convert("RGBA")
        return im.resize((max(1, round(im.width * size / im.height)), size), Image.LANCZOS)
    return round_logo(src, size)


def make_veil(W, H, vertical, path):
    """A dark band rising from the bottom behind the lyrics (the "prayer" lyric style), with a thin gold rule and cross."""
    band = int(H * (0.30 if vertical else 0.46))
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    top = H - band
    for y in range(band):
        t = min(1.0, y / (band * 0.81))
        d.line((0, top + y, W, top + y), fill=(6, 6, 18, int(199 * t * t * (3 - 2 * t))))
    cx, ry = W // 2, H - int(band * 0.21)
    s = W / 1920 if not vertical else 1080 / 1920 * 1.4
    for sign in (-1, 1):
        for x in range(int(25 * s), int(214 * s)):
            d.line((cx + sign * x, ry, cx + sign * x, ry + 1), fill=(236, 190, 112, int(200 * (214 * s - x) / (189 * s))))
    c = [(-4, 4), (4, 4), (3, 16), (15, 15), (15, 24), (3, 23), (4, 36), (-4, 36), (-3, 23), (-15, 24), (-15, 15), (-3, 16)]
    d.polygon([(cx + x * s, ry - 16 * s + y * s) for x, y in c], fill=(247, 214, 146, 255))
    im.save(path)
    return path
