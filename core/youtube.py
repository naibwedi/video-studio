"""YouTube upload pack, written to exports/<name>/YouTube/ (nothing is uploaded):
- youtube.txt: title, description (chapters, credits, lyrics, image credits, hashtags) and tags, ready to paste
- chapters.txt: the chapter list on its own
- <name>.srt: the subtitles file to upload as captions
- thumbnail.jpg: 1280x720 from a frame of the finished video (when one is rendered)

Chapters come from "chapters": [[seconds, "label"], ...] in project.json, or are found from the lyric sections.
"""
import json, os, re, shutil
from . import brand, overlays, paths, project

BASE_TAGS = ["Eritrean Orthodox", "Tewahedo mezmur", "Tigrinya mezmur", "Orthodox Tewahedo", "ኦርቶዶክስ ተዋህዶ", "መዝሙር", "Eritrean mezmur", "Orthodox hymn",
             "new mezmur", "lyrics video", "ትግርኛ"]


def clock(t):
    return f"{int(t // 60)}:{int(t % 60):02d}"


def credits(p):
    """Credit lines for the photos used that need one (CC BY / CC BY-SA); public-domain and CC0 need none."""
    try:
        src = json.load(open(os.path.join(paths.ROOT, "library", "sources.json"), encoding="utf-8"))
    except (OSError, ValueError):
        return []
    out = []
    for sh in p.get("_shots") or p.get("shots") or []:
        s = src.get(str(sh.get("clip")))
        if s and str(s.get("license", "")).upper().startswith("CC BY"):
            line = f"{s['title'].rsplit('.', 1)[0]} - {re.sub('<[^>]+>', '', s.get('author', '')).strip()} - {s['license']} - {s.get('page', '')}"
            if line not in out:
                out.append(line)
    return out


def chapters(p):
    """[(seconds, label)] for YouTube: starts at 0:00, at least 3, each at least 10 s long; [] when the song has too few sections."""
    if p.get("chapters"):
        ch = sorted((float(t), str(l).strip()) for t, l in p["chapters"] if str(l).strip())
    else:
        lines = sorted((l for l in p["subtitles"]["lines"] if l["text"].strip()), key=lambda l: l["start"])
        ch, prev_end = [(0.0, (p["title"] or p["_name"]).split(" · ")[0])], None
        for l in lines:
            if prev_end is None or l["start"] - prev_end >= 3.5:      # a pause in the singing starts a new section
                text = l["text"].strip()
                ch.append((float(l["start"]), text if len(text) <= 42 else text[:40].rsplit(" ", 1)[0] + "…"))
            prev_end = l["end"]
    out = []
    for t, lab in ch:
        if out and t - out[-1][0] < 10:
            continue
        out.append((t, lab))
    if out and out[0][0] != 0:
        out.insert(0, (0.0, (p["title"] or p["_name"]).split(" · ")[0]))
    return out if len(out) >= 3 else []


def make(name, thumb_at=None):
    p = project.load(name)
    ch = p["channel"]
    title = (p["title"] or name).split(" · ")[0]
    lines = sorted(p["subtitles"]["lines"], key=lambda l: l["start"])
    theme = [w for w in p.get("theme") or []]
    yt_title = f"{title} | New Tigrinya Orthodox Mezmur (Lyrics) | {ch['name']}"[:100]
    desc = [f"{title}", f"Tigrinya Orthodox Tewahedo mezmur with lyrics, from {ch['name']}.", "",
            "Subscribe for more mezmur: " + (ch.get("handle") or ""), "Please like, share and leave a prayer or a blessing in the comments.", ""]
    ch = chapters(p)
    if ch:
        desc += ["Chapters:"] + [f"{clock(t)} {lab}" for t, lab in ch] + [""]
    cr = brand.credits_cfg(p)
    if cr:
        desc += ["Credits:"] + [f"{role}: {who}" for role, who in cr["items"]] + [""]
    if lines:                     # with chapters the lyric lines carry no times (YouTube would read them as chapters too)
        desc += ["Lyrics / ግጥሚ:", ""]
        desc += [l["text"] for l in lines] if ch else [f"{clock(l['start'])}  {l['text']}" for l in lines]
        desc += [""]
    cred = credits(p)
    if cred:
        desc += ["Image credits:"] + cred + [""]
    desc += ["#EritreanOrthodox #TewahedoMezmur #TigrinyaMezmur " + " ".join("#" + w.replace(" ", "") for w in theme[:3]).strip()]
    tags = list(dict.fromkeys(theme + BASE_TAGS + [title]))
    total = 0
    kept = []
    for t in tags:                                     # YouTube allows about 500 characters of tags
        if total + len(t) + 1 > 480:
            break
        kept.append(t)
        total += len(t) + 1
    text = ("TITLE\n" + yt_title + "\n\nDESCRIPTION\n" + "\n".join(desc).strip() + "\n\nTAGS (comma separated)\n" + ", ".join(kept) + "\n")
    out = os.path.join(paths.EXPORTS, name, "YouTube")
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, "youtube.txt")
    open(path, "w", encoding="utf-8").write(text)
    if ch:
        open(os.path.join(out, "chapters.txt"), "w", encoding="utf-8").write("".join(f"{clock(t)} {lab}\n" for t, lab in ch))
    if lines:
        overlays.write_srt(p, os.path.join(out, f"{name}.srt"))
    from . import thumb
    video, _ = thumb.source_video(name)
    if video:
        if thumb_at is None:
            thumb_at = float(p.get("thumbnail_at") or (ch[1][0] + 6 if len(ch) > 1 else min(p["duration"] / 3, 60)))
        thumb.make(p, thumb_at, (p["title"] or name).split(" · ")[0], p["channel"]["name"], os.path.join(out, "thumbnail.jpg"), video)
    return path, text
