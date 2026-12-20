"""Search the internet for footage and pictures and add them to the library.

Source: Wikimedia Commons (no key). Only files with a licence that allows use in a video are listed:
public domain, CC0, CC BY and CC BY-SA (never "NoDerivatives" or "NonCommercial").
CC BY / CC BY-SA files need a credit line; it is saved in library/sources.json and `core/youtube.py` adds it to the description.
Downloads go through curl (Python's own SSL fails on this PC).
"""
import json, os, re, subprocess, tempfile, urllib.parse
from . import draft, media, paths

API = "https://commons.wikimedia.org/w/api.php"
UA = "video-studio/1.0 (lyric video tool)"
OK_LICENSE = re.compile(r"^(cc0|pd\b|public domain|cc[ -]by(?!.*(nd|nc))|cc[ -]by-sa(?!.*(nd|nc)))", re.I)
SOURCES = os.path.join(paths.LIBRARY, "sources.json")


def _curl(url, out=None, timeout=300):
    cmd = ["curl", "-sL", "--fail", "-A", UA, "--max-time", str(timeout)]
    r = subprocess.run(cmd + (["-o", out] if out else []) + [url], capture_output=True)
    if r.returncode:
        raise ValueError("The download failed (the site may be busy). Try again in a minute.")
    return r.stdout


def _plain(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html or "")).strip()


def search(query, kind="photo", limit=24):
    """[{title, thumb, url, license, author, page, kind, w, h, dur}] from Wikimedia Commons, usable licences only."""
    query = (query or "").strip()
    if not query:
        return []
    ft = "video" if kind == "video" else "bitmap"
    q = urllib.parse.urlencode({
        "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrlimit": 50,
        "gsrsearch": f"{query} filetype:{ft}", "prop": "imageinfo",
        "iiprop": "url|size|mime|extmetadata|mediatype", "iiurlwidth": 2400 if kind != "video" else 320, "iiextmetadatafilter": "LicenseShortName|Artist|ObjectName"})
    data = json.loads(_curl(f"{API}?{q}", timeout=40) or b"{}")
    out = []
    for pg in sorted((data.get("query", {}).get("pages") or {}).values(), key=lambda x: x.get("index", 0)):
        ii = (pg.get("imageinfo") or [{}])[0]
        md = ii.get("extmetadata") or {}
        lic = _plain((md.get("LicenseShortName") or {}).get("value", ""))
        if not OK_LICENSE.search(lic):
            continue
        w, h = ii.get("width") or 0, ii.get("height") or 0
        if kind != "video" and (min(w, h) < 700 or ii.get("mime") == "image/svg+xml"):
            continue
        title = pg["title"].removeprefix("File:")
        out.append({"title": title, "thumb": ii.get("thumburl") if kind == "video" or not ii.get("thumburl") else
                    re.sub(r"/\d+px-", "/320px-", ii["thumburl"]), "url": ii.get("thumburl") if kind != "video" else ii.get("url"),
                    "license": lic, "author": _plain((md.get("Artist") or {}).get("value", "")), "page": ii.get("descriptionurl", ""),
                    "kind": kind, "w": w, "h": h})
        if len(out) >= limit:
            break
    return out


STD_WIDTHS = (3840, 1920, 1280, 960, 500)   # the only thumbnail sizes Wikimedia serves without blocking


def _fair_url(url, width):
    """Wikimedia throttles the full-size originals; a standard-size thumbnail of the picture is served freely."""
    m = re.match(r"https://upload\.wikimedia\.org/wikipedia/commons/(?!thumb/)(\w/\w\w)/([^/?]+)", url)
    if not m:
        return url
    ext = os.path.splitext(m[2])[1].lower()
    w = next((x for x in STD_WIDTHS if x <= (width or 1280)), 500)
    name = m[2] + ("" if ext in (".jpg", ".jpeg", ".png") else ".jpg")
    return f"https://upload.wikimedia.org/wikipedia/commons/thumb/{m[1]}/{m[2]}/{w}px-{name}"


def import_item(item, query=""):
    """Download one search result into the library. Returns {"id", "kind", "dur"}."""
    url, title = str(item.get("url", "")), str(item.get("title", "media"))
    if not re.match(r"https://(upload|thumb)\.wikimedia\.org/", url):
        raise ValueError("Only Wikimedia Commons files can be added from here.")
    if item.get("kind") != "video":
        url = _fair_url(url, item.get("w"))
    ext = os.path.splitext(urllib.parse.urlparse(url).path)[1].lower() or ".jpg"
    d = tempfile.mkdtemp(prefix="vs-dl-")
    src = os.path.join(d, "file" + ext)
    try:
        _curl(url, src, timeout=900)
        res = media.add(src, os.path.splitext(title)[0] + ext)
    finally:
        for f in os.listdir(d):
            os.remove(os.path.join(d, f))
        os.rmdir(d)
    tags = draft.load()
    tags[res["id"]]["tags"] = ["web"] + [t for t in tags[res["id"]]["tags"] if t != "mine"]
    json.dump(tags, open(draft.TAGS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    try:
        src_db = json.load(open(SOURCES, encoding="utf-8"))
    except (OSError, ValueError):
        src_db = {}
    src_db[res["id"]] = {"kind": res["kind"], "title": title, "author": str(item.get("author", "")), "license": str(item.get("license", "")),
                         "page": str(item.get("page", "")), "query": query}
    json.dump(src_db, open(SOURCES, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return res
