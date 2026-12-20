"""Load a project.json, fill in defaults, and resolve things like "L3" (= start of lyric line 3) into seconds."""
import copy, json, os, re, sys
from . import brand, paths

DEFAULTS = {
    "title": "",
    "channel": {"name": "seb tibeb ሰብ ጥበብ", "handle": "@sebtibeb-tube"},
    "theme": [],
    "fps": 24,
    "crossfade": 0.6,
    "sizes": ["16x9", "9x16"],
    "fade_in": 1.0,
    "fade_out": 2.5,
    "audio_fade_in": 0.4,
    "audio_fade_out": 3.5,
    "grade": {"contrast": 1.05, "saturation": 0.92, "brightness": -0.015,
              "colorbalance": "rs=-0.02:bs=0.04:rh=0.04:bh=-0.03", "vignette": True, "grain": 2},
    "subtitles": {"enabled": True, "font": "Ebrima", "size": {"16x9": 54, "9x16": 64},
                  "margin_v": {"16x9": 70, "9x16": 400}, "pad": 0.05, "lines": []},
    "overlays": {
        "logo": {"image": "library/brand/logo.jpg", "in": 9.5, "out": 104.0, "fade_out": 0.8},
        "title_card": None,
        "end_card": None,
        "popups": [],
        "popup_style": "native",
    },
    "fx": {"glow": 0.0, "dust": False, "pulse": 0.0, "flash": []},
    "intro": False,      # true = the brand intro clip plays over the first seconds (see library/brand/brand.json)
    "credits": None,     # true or {"items": [[role, name]...], "show": [[a, b]...]} = the credits bar
    "layout": None,      # e.g. {"kind": "lyric-panel", ...}: a whole-video design rendered by core/layouts (instead of shots)
    "shots": [],
}
SIZES = {"16x9": (1920, 1080), "9x16": (1080, 1920)}
TRANSITIONS = ("fade", "fadeblack", "dissolve", "wipeleft", "wiperight", "slideleft", "slideright", "circleopen", "zoomin", "smoothleft")


def merge(base, extra):
    out = copy.deepcopy(base)
    for k, v in (extra or {}).items():
        out[k] = merge(out[k], v) if isinstance(out.get(k), dict) and isinstance(v, dict) else v
    return out


def project_dir(name):
    return os.path.join(paths.PROJECTS, name)


def json_path(name):
    return os.path.join(project_dir(name), "project.json")


def load(name):
    path = json_path(name)
    if not os.path.exists(path):
        sys.exit(f"No project '{name}'. Expected {path}  (try: python studio.py list)")
    raw = json.load(open(path, encoding="utf-8"))
    base = DEFAULTS if raw.get("brand") is False else merge(DEFAULTS, brand.defaults())
    p = merge(base, raw)
    p["_name"], p["_dir"] = name, project_dir(name)
    if "audio" not in p:
        sys.exit("project.json needs an \"audio\" file")
    p["_audio"] = resolve_file(p, p["audio"])
    p["duration"] = float(p.get("duration") or audio_seconds(p["_audio"]))
    lines = p["subtitles"]["lines"]
    if not p["shots"] and (p.get("layout") or {}).get("background"):
        p["shots"] = [{"at": 0, "clip": p["layout"]["background"], "motion": "static"}]   # so the editor shows the picture
    p["_shots"] = [resolve_shot(p, s, lines) for s in p["shots"]]
    p["_shots"].sort(key=lambda s: s["at"])
    return p


def save_raw(name, mutate):
    """Read project.json as written, let `mutate` edit it, write it back (keeps a .bak)."""
    path = json_path(name)
    raw = json.load(open(path, encoding="utf-8"))
    open(path + ".bak", "w", encoding="utf-8").write(json.dumps(raw, ensure_ascii=False, indent=1))
    mutate(raw)
    open(path, "w", encoding="utf-8").write(json.dumps(raw, ensure_ascii=False, indent=1))


def resolve_file(p, ref):
    """A project file can be given relative to the project folder, relative to the studio root, or absolute."""
    for base in (p["_dir"], paths.ROOT, ""):
        cand = os.path.join(base, ref) if base else ref
        if os.path.exists(cand):
            return os.path.abspath(cand)
    sys.exit(f"File not found: {ref}")


def resolve_clip(p, clip):
    """'6988904' -> library/stock/p6988904.mp4, otherwise treat it as a path (video or still image)."""
    if re.fullmatch(r"(pb)?\d+", str(clip)):
        f = paths.stock_path(clip)
        if not os.path.exists(f):
            sys.exit(f"Stock clip {clip} is not downloaded. Run: python studio.py fetch-ids {clip}:<fps>   (or fetch with a search)")
        return f
    return resolve_file(p, str(clip))


def at_time(value, lines):
    """number of seconds, 'L3' = start of lyric line 3, 'L3m' = middle of line 3, 'L3e' = its end."""
    if isinstance(value, (int, float)) or re.fullmatch(r"\d+(\.\d+)?", str(value)):
        return float(value)
    m = re.fullmatch(r"L(\d+)([mse]?)", str(value))
    if not m:
        sys.exit(f"Bad time '{value}' (use seconds or L<number>, L<number>m, L<number>e)")
    ln = lines[int(m[1]) - 1]
    a, b = float(ln["start"]), float(ln["end"])
    return {"": a, "s": a, "m": (a + b) / 2, "e": b}[m[2]]


def resolve_shot(p, s, lines):
    return {"at": at_time(s["at"], lines), "file": resolve_clip(p, s["clip"]), "clip": str(s["clip"]),
            "start": float(s.get("start", 0)), "pan": float(s.get("pan", 0.5)),
            "motion": s.get("motion", "drift"), "look": s.get("look") or None, "move": s.get("move") or None,
            "transition": s.get("transition") if s.get("transition") in TRANSITIONS else "fade"}   # how this shot is entered from the previous one


def audio_seconds(path):
    import re as _re, subprocess
    r = subprocess.run([paths.ffmpeg(), "-hide_banner", "-i", path], capture_output=True, text=True)
    m = _re.search(r"Duration: (\d+):(\d+):([\d.]+)", r.stderr)
    return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])


# ---------------------------------------------------------------- archive (put a project away without deleting it)
def _free(base, name):
    dest, k = os.path.join(base, name), 2
    while os.path.exists(dest):
        dest, k = os.path.join(base, f"{name}-{k}"), k + 1
    return dest


def archive(name):
    """Move projects/<name> to archive/<name>. Its exports stay where they are. Returns the new folder."""
    src = os.path.join(paths.PROJECTS, name)
    if not re.fullmatch(r"[\w-]+", name or "") or not os.path.exists(os.path.join(src, "project.json")):
        raise SystemExit(f"No project '{name}'")
    os.makedirs(paths.ARCHIVE, exist_ok=True)
    dest = _free(paths.ARCHIVE, name)
    os.rename(src, dest)
    return dest


def unarchive(name):
    """Bring archive/<name> back into projects/ (as <name>-2 if that name is taken). Returns the project name."""
    src = os.path.join(paths.ARCHIVE, name)
    if not re.fullmatch(r"[\w-]+", name or "") or not os.path.exists(os.path.join(src, "project.json")):
        raise SystemExit(f"No archived project '{name}'")
    dest = _free(paths.PROJECTS, name)
    os.rename(src, dest)
    return os.path.basename(dest)


def archived():
    """[{name, title}] of archived projects."""
    out = []
    if os.path.isdir(paths.ARCHIVE):
        for n in sorted(os.listdir(paths.ARCHIVE)):
            f = os.path.join(paths.ARCHIVE, n, "project.json")
            if os.path.exists(f):
                try:
                    title = json.load(open(f, encoding="utf-8")).get("title") or n
                except ValueError:
                    title = n
                out.append({"name": n, "title": title})
    return out
