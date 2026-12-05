"""Your own media: add a photo or a video from your PC to the clip library (library/stock).

A photo becomes a 12 second clip (soft blurred background, the photo in front, so any shape fills the frame; a portrait photo makes a
portrait clip). A video is re-encoded without sound, at most 1920 pixels on its long side. Each gets the next number from 9100001 and
is tagged "mine" plus the words of its file name, so you can find it in the Media panel.
"""
import json, os, re, subprocess
from . import draft, paths

FIRST_ID = 9100001
PHOTO_SECONDS = 12
PHOTO_EXT = (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif")
VIDEO_EXT = (".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi", ".ogv")


def next_id():
    ids = [int(f[1:-4]) for f in os.listdir(paths.STOCK) if re.fullmatch(r"p\d+\.mp4", f)] if os.path.isdir(paths.STOCK) else []
    return str(max([FIRST_ID - 1] + [i for i in ids if FIRST_ID <= i < 9200000]) + 1)


def _video_size(path):
    r = subprocess.run([paths.ffmpeg(), "-hide_banner", "-i", path], capture_output=True, text=True)
    m = re.search(r"Video:.*?(\d{2,5})x(\d{2,5})", r.stderr)
    if not m:
        raise ValueError("That file has no picture ffmpeg can read.")
    rot = re.search(r"rotate\s*:\s*(-?\d+)", r.stderr)
    w, h = int(m[1]), int(m[2])
    return (h, w) if rot and abs(int(rot[1])) in (90, 270) else (w, h)


def _photo(src, out):
    from PIL import Image, ImageOps
    im = ImageOps.exif_transpose(Image.open(src)).convert("RGB")
    portrait = im.height > im.width * 1.05
    W, H = (1080, 1920) if portrait else (1920, 1080)
    tmp = out + ".src.jpg"
    im.save(tmp, quality=95)
    fc = (f"[0:v]split[a][b];[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},gblur=sigma=40,eq=brightness=-0.12[bg];"
          f"[b]scale={W}:{H}:force_original_aspect_ratio=decrease[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,format=yuv420p[v]")
    try:
        subprocess.run([paths.ffmpeg(), "-y", "-loglevel", "error", "-loop", "1", "-t", str(PHOTO_SECONDS), "-i", tmp, "-filter_complex", fc,
                        "-map", "[v]", "-r", "25", "-c:v", "libx264", "-crf", "18", "-preset", "veryfast", out], check=True)
    finally:
        os.path.exists(tmp) and os.remove(tmp)


def _video(src, out):
    w, h = _video_size(src)
    vf = "scale='min(1920,iw)':-2" if w >= h else "scale=-2:'min(1920,ih)'"
    subprocess.run([paths.ffmpeg(), "-y", "-loglevel", "error", "-i", src, "-vf", vf + ",format=yuv420p", "-an", "-c:v", "libx264", "-crf", "18",
                    "-preset", "veryfast", "-movflags", "+faststart", out], check=True)


def add(src, filename):
    """Convert the file at `src` (its real name is `filename`) into a library clip. Returns {"id", "kind", "dur"}."""
    ext = os.path.splitext(filename)[1].lower()
    if ext not in PHOTO_EXT + VIDEO_EXT:
        raise ValueError("Use a photo (jpg, png, webp) or a video (mp4, mov, mkv, webm).")
    os.makedirs(paths.STOCK, exist_ok=True)
    cid = next_id()
    out = paths.stock_path(cid)
    tmp = out + ".tmp.mp4"
    try:
        (_photo if ext in PHOTO_EXT else _video)(src, tmp)
        os.replace(tmp, out)
    except subprocess.CalledProcessError:
        raise ValueError("ffmpeg could not read that file.")
    finally:
        os.path.exists(tmp) and os.remove(tmp)
    dur = round(max(0.0, __import__("core.stock", fromlist=["x"]).duration_of(out)), 2)
    words = [w for w in re.split(r"[^a-z0-9]+", os.path.splitext(filename)[0].lower()) if len(w) > 1][:6]
    tags = draft.load()
    tags[cid] = {"people": 0, "tags": ["mine"] + words, "dur": dur}
    json.dump(tags, open(draft.TAGS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return {"id": cid, "kind": "photo" if ext in PHOTO_EXT else "video", "dur": dur}
