"""`studio qc`: look for problems before you watch. Runs by itself after every `studio build`.

Project checks (no render needed): lyric lines out of order / too long, letters the lyric font cannot draw, shots too short,
missing clips, overlays past the end, credits bar over the lyrics.
File checks (on a rendered video): picture size, frame rate and frame count, colour tags, decode errors, black or frozen
frames, long silences, loudness and clipping, the music still in sync with the song file and at the same level,
and the corner logo really visible. The result is also written next to the video as <video>.qc.html.
"""
import glob, html, json, os, re, subprocess, time
import numpy as np
from . import brand, fonts, paths, project, textstyle


def project_checks(p):
    notes = []   # (level, text)
    lines = p["subtitles"]["lines"]
    dur = p["duration"]
    for i, ln in enumerate(lines, 1):
        a, b = float(ln["start"]), float(ln["end"])
        if b <= a:
            notes.append(("ERROR", f"lyric line {i}: ends before it starts ({a} -> {b})"))
        if b - a > 10:
            notes.append(("WARN", f"lyric line {i}: stays on screen {b - a:.1f}s (long)"))
        if a < 0 or b > dur + 0.01:
            notes.append(("ERROR", f"lyric line {i}: outside the video (0 - {dur:.1f}s)"))
        if i > 1 and a < float(lines[i - 2]["end"]) - 0.01:
            notes.append(("WARN", f"lyric lines {i - 1} and {i} overlap"))
    cuts = [s["at"] for s in p["_shots"]] + [dur]
    for i, s in enumerate(p["_shots"]):
        if cuts[i + 1] - cuts[i] < 1.5:
            notes.append(("WARN", f"shot {i + 1} ({s['clip']}) is only {cuts[i + 1] - cuts[i]:.1f}s long"))
        if s["at"] > dur:
            notes.append(("ERROR", f"shot {i + 1} starts after the end of the song"))
    if p["_shots"] and p["_shots"][0]["at"] > 0.01:
        notes.append(("WARN", "the first shot does not start at 0 (it will be moved to 0)"))
    notes += glyph_checks(p)
    cr = brand.credits_cfg(p)
    pos = textstyle.clean(p["subtitles"].get("style"))["position"]
    if cr and pos == "bottom" and not p.get("layout"):
        for a, b in cr["show"]:
            hit = [i for i, ln in enumerate(lines, 1) if float(ln["start"]) < b and float(ln["end"]) > a]
            if hit:
                notes.append(("WARN", f"the credits bar ({a:.1f}-{b:.1f}s) covers lyric line {hit[0]}{'...' if len(hit) > 1 else ''} at the bottom"))
    ov = p["overlays"]
    if ov.get("logo"):
        try:
            project.resolve_file(p, ov["logo"]["image"])
        except SystemExit:
            notes.append(("ERROR", f"logo image {ov['logo']['image']} not found"))
    for key in ("title_card", "end_card"):
        if ov.get(key) and float(ov[key].get("in", 0)) > dur:
            notes.append(("ERROR", f"{key} starts after the end"))
    for e in ov.get("popups") or []:
        t = e if isinstance(e, (int, float)) else e.get("at", 0)
        length = 5.0 if isinstance(e, (int, float)) else e.get("dur", 5.0)
        if t + length > dur:
            notes.append(("WARN", f"the subscribe pop-up at {t}s would run past the end of the video"))
    return notes


def font_file(p):
    lay = p.get("layout") or {}
    if lay.get("font"):
        try:
            return project.resolve_file(p, lay["font"]) if not lay["font"] in fonts.FONTS else os.path.join(fonts.LIB, fonts.FONTS[lay["font"]][1])
        except SystemExit:
            return None
    fid = fonts.clean(textstyle.clean(p["subtitles"].get("style"))["font"])
    return os.path.join(fonts.LIB, fonts.FONTS[fid][1]) if fonts.FONTS[fid][1] else os.path.join(paths.FONTS_DIR, "ebrima.ttf")


def glyph_checks(p):
    """Letters in the lyrics (and title) that the lyric font has no shape for: they would show as empty boxes."""
    path = font_file(p)
    if not path or not os.path.exists(path):
        return []
    try:
        from fontTools.ttLib import TTFont
    except ImportError:
        return [("INFO", "font check skipped (pip install fonttools)")]
    cmap = TTFont(path, lazy=True).getBestCmap() or {}
    text = "".join(l["text"] for l in p["subtitles"]["lines"]) + ((p.get("layout") or {}).get("title") or "")
    if p.get("layout"):   # layouts swap punctuation the font lacks for a look-alike it has
        from .layouts import lyric_panel
        text = lyric_panel.drawable(text, path)
    missing = sorted({c for c in text if not c.isspace() and ord(c) not in cmap})
    if not missing:
        return []
    shown = " ".join(f"{c} (U+{ord(c):04X})" for c in missing[:8])
    level = "WARN" if p.get("layout") else "INFO"   # the subtitle renderer falls back to Ebrima; a layout draws with this font only
    return [(level, f"the lyric font {os.path.basename(path)} has no {shown}{' ...' if len(missing) > 8 else ''}")]


def stream_info(path):
    err = subprocess.run([paths.ffmpeg(), "-hide_banner", "-i", path], capture_output=True, text=True).stderr
    v = re.search(r"Video: .*", err)
    vl = v[0] if v else ""
    size = re.search(r", (\d{3,4})x(\d{3,4})", vl)
    fps = re.search(r"([\d.]+) fps", vl)
    return {"width": int(size[1]) if size else None, "height": int(size[2]) if size else None,
            "fps": float(fps[1]) if fps else None, "bt709": "bt709" in vl, "audio": "Audio:" in err}


def frame_count(path):
    err = subprocess.run([paths.ffmpeg(), "-hide_banner", "-i", path, "-map", "0:v", "-c", "copy", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    m = re.findall(r"frame=\s*(\d+)", err)
    return int(m[-1]) if m else None


def pcm(path, start, length, rate=8000):
    r = subprocess.run([paths.ffmpeg(), "-v", "error", "-ss", f"{start:.3f}", "-t", f"{length:.3f}", "-i", path, "-map", "0:a:0",
                        "-ac", "1", "-ar", str(rate), "-f", "s16le", "-"], capture_output=True)
    return np.frombuffer(r.stdout, np.int16).astype(np.float32)


def audio_match(video, song, dur, fade_in, fade_out, offset=0.0):
    """Compare the video's sound with the song file at three places: offset in ms (sync) and level difference in dB."""
    rate, L = 8000, 6.0
    out = []
    for frac in (0.2, 0.5, 0.8):
        t = min(max(fade_in + 2, dur * frac), dur - fade_out - L - 2)
        a, b = pcm(song, t + offset, L, rate), pcm(video, t, L, rate)
        n = min(len(a), len(b))
        if n < rate:
            continue
        a, b = a[:n] - a[:n].mean(), b[:n] - b[:n].mean()
        size = 1 << (2 * n - 1).bit_length()
        corr = np.fft.irfft(np.fft.rfft(b, size) * np.conj(np.fft.rfft(a, size)), size)
        lag = int(np.argmax(np.r_[corr[-rate // 2:], corr[:rate // 2]])) - rate // 2   # search +-0.5 s
        peak = corr[lag % size] / (np.sqrt((a * a).sum() * (b * b).sum()) + 1e-9)
        db = 20 * np.log10((np.sqrt((b * b).mean()) + 1e-9) / (np.sqrt((a * a).mean()) + 1e-9))
        out.append({"at": round(t, 1), "offset_ms": round(lag * 1000 / rate, 1), "match": round(float(peak), 3), "level_db": round(float(db), 2)})
    return out


def logo_visible(path, logo_png, times):
    """How well the frames match the logo picture where the logo sits (1 = identical, around 0 = not there)."""
    from PIL import Image
    lg = np.asarray(Image.open(logo_png).convert("RGBA"), np.float32)
    ys, xs = np.nonzero(lg[..., 3] > 120)
    if not len(xs):
        return []
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    ref = lg[y0:y1, x0:x1, :3].mean(2)
    m = lg[y0:y1, x0:x1, 3] > 120
    H, W = lg.shape[:2]
    scores = []
    for t in times:
        r = subprocess.run([paths.ffmpeg(), "-v", "error", "-ss", f"{t:.2f}", "-i", path, "-frames:v", "1", "-vf", f"scale={W}:{H}",
                            "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
        if len(r.stdout) != W * H * 3:
            continue
        fr = np.frombuffer(r.stdout, np.uint8).reshape(H, W, 3)[y0:y1, x0:x1].astype(np.float32).mean(2)
        a, b = ref[m] - ref[m].mean(), fr[m] - fr[m].mean()
        scores.append(round(float((a * b).sum() / (np.sqrt((a * a).sum() * (b * b).sum()) + 1e-9)), 3))
    return scores


def manifest(path):
    f = os.path.splitext(path)[0] + ".qc.json"
    return json.load(open(f, encoding="utf-8")) if os.path.exists(f) else None


def check_file(path, p=None, quiet=False):
    """Every file check on one rendered video. Uses <video>.qc.json (written by the build) for what to expect."""
    m = manifest(path) or {}
    if p is None and m.get("project"):
        p = project.load(m["project"])
    dur = m.get("duration") or (p["duration"] if p else 0)
    fps = m.get("fps") or (p["fps"] if p else 24)
    fade_in, fade_out = m.get("fade_in", 1.0), m.get("fade_out", 2.5)
    notes, info = [], {"file": path}
    si = stream_info(path)
    info.update(si)
    if m.get("width") and (si["width"], si["height"]) != (m["width"], m["height"]):
        notes.append(("ERROR", f"picture is {si['width']}x{si['height']}, expected {m['width']}x{m['height']}"))
    if si["fps"] and abs(si["fps"] - fps) > 0.01:
        notes.append(("ERROR", f"frame rate {si['fps']}, expected {fps}"))
    if not si["bt709"]:
        notes.append(("WARN", "no BT.709 colour tags: some players and YouTube may show the colours slightly washed out"))
    n = frame_count(path)
    info["frames"] = n
    want = m.get("frames") or round(dur * fps)
    if n is not None and abs(n - want) > 1:
        notes.append(("ERROR", f"{n} frames, expected {want} ({(n - want) / fps:+.2f}s)"))
    if not si["audio"] and m.get("audio"):
        notes.append(("ERROR", "the video has no sound"))
    n2, i2 = media_checks(path, dur, fade_in, fade_out)
    notes += n2
    info.update(i2)
    song = m.get("audio") or (p["_audio"] if p else None)
    if si["audio"] and song and os.path.exists(song):
        am = audio_match(path, song, dur, fade_in, fade_out, float(m.get("audio_offset") or 0))
        info["audio_match"] = am
        for r in am:
            if r["match"] < 0.5:
                notes.append(("ERROR", f"at {r['at']}s the sound does not match the song file (similarity {r['match']})"))
            elif abs(r["offset_ms"]) > 1000 / fps:
                notes.append(("ERROR", f"at {r['at']}s the sound is {r['offset_ms']:+.0f} ms out of sync with the song"))
            elif abs(r["level_db"]) > 1.5:
                notes.append(("WARN", f"at {r['at']}s the sound is {r['level_db']:+.1f} dB louder/quieter than the song file"))
    if m.get("logo_png") and os.path.exists(m["logo_png"]):
        t0 = float(m.get("logo_in") or 0) + 3
        end = min(dur - fade_out, float(m["logo_out"]) if m.get("logo_out") else dur)     # the logo may leave before the end
        times = [t for t in (t0, (t0 + end) / 2, end - 8) if 0 <= t0 <= t < end] or [max(0.5, min(end, dur) / 2)]
        sc = logo_visible(path, m["logo_png"], times)
        info["logo_scores"] = sc
        if sc and max(sc) < 0.35:
            notes.append(("ERROR", f"the corner logo is not visible (match {max(sc)})"))
        elif sc and min(sc) < 0.35:
            notes.append(("WARN", f"the corner logo is hard to see in places (match {sc})"))
    if not quiet:
        for level, text in notes:
            print(f"  {level:5} {text}")
    return notes, info


def media_checks(path, dur, fade_in=1.0, fade_out=2.5):
    notes, info = [], {}
    ff = paths.ffmpeg()
    r = subprocess.run([ff, "-hide_banner", "-nostats", "-i", path, "-vf", "blackdetect=d=0.4:pix_th=0.04,freezedetect=n=0.001:d=6",
                        "-af", "ebur128=peak=true,silencedetect=n=-50dB:d=1.5", "-f", "null", "-"], capture_output=True, text=True)
    err = r.stderr
    for m in re.finditer(r"black_start:([\d.]+) black_end:([\d.]+)", err):
        a, b = float(m[1]), float(m[2])
        if (a < 0.05 and b <= fade_in + 0.6) or b >= dur - 0.1:
            continue   # the fade in / fade out
        notes.append(("WARN", f"black frames from {a:.1f}s to {b:.1f}s"))
    for m in re.finditer(r"freeze_start: ([\d.]+)[\s\S]*?freeze_duration: ([\d.]+)", err):
        a, d = float(m[1]), float(m[2])
        if a + d < dur - fade_out - 0.5:
            notes.append(("WARN", f"the picture stands still from {a:.1f}s for {d:.1f}s"))
    errs = [l for l in err.splitlines() if re.search(r"\berror\b|corrupt|Invalid NAL", l, re.I) and "Error while filtering" not in l]
    if errs:
        notes.append(("ERROR", f"{len(errs)} decode errors, first: {errs[0][:120]}"))
    for m in re.finditer(r"silence_start: ([\d.]+)", err):
        a = float(m[1])
        if a < dur - fade_out - 1:
            notes.append(("WARN", f"silence starting at {a:.1f}s"))
    lufs = re.findall(r"I:\s+(-?[\d.]+) LUFS", err)
    peak = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", err)
    if lufs:
        info["loudness"] = float(lufs[-1])
        if info["loudness"] > -9:
            notes.append(("WARN", f"very loud: {info['loudness']} LUFS (YouTube turns it down; -14 is typical)"))
        elif info["loudness"] < -22:
            notes.append(("WARN", f"quiet: {info['loudness']} LUFS"))
    if peak:
        info["peak"] = float(peak[-1])
        if info["peak"] > -0.5:
            notes.append(("WARN", f"audio peaks at {info['peak']} dBFS (may clip)"))
    return notes, info


def file_checks(path, dur, fade_in=1.0, fade_out=2.5):   # kept for older callers
    return media_checks(path, dur, fade_in, fade_out)


def report_html(path, notes, info):
    """<video>.qc.html: PASS / FAIL, every note, the numbers, and a strip of frames to eyeball."""
    strip = os.path.splitext(path)[0] + ".qc.jpg"
    dur = info.get("frames") and info["frames"] / (info.get("fps") or 24) or 60
    sel = "+".join(f"eq(n\\,{int(dur * (k + 0.5) / 8 * (info.get('fps') or 24))})" for k in range(8))
    subprocess.run([paths.ffmpeg(), "-v", "error", "-y", "-i", path, "-vf", f"select='{sel}',scale=-2:200,tile=4x2", "-frames:v", "1",
                    "-update", "1", strip], capture_output=True)
    errors = [n for n in notes if n[0] == "ERROR"]
    verdict = "FAIL" if errors else "PASS"
    color = "#c0392b" if errors else "#2e8b57"
    rows = "".join(f"<tr><td class={l.lower()}>{l}</td><td>{html.escape(t)}</td></tr>" for l, t in notes) or "<tr><td class=ok>OK</td><td>No problems found.</td></tr>"
    facts = {k: v for k, v in info.items() if k not in ("file",)}
    doc = f"""<!doctype html><meta charset=utf-8><title>QC {html.escape(os.path.basename(path))}</title>
<style>body{{font:15px system-ui;background:#0b1020;color:#eee;max-width:1000px;margin:24px auto}}h1 span{{background:{color};padding:2px 12px;border-radius:6px}}
td{{padding:4px 10px;vertical-align:top}}.error{{color:#ff6b6b}}.warn{{color:#f5c542}}.info,.ok{{color:#8fd19e}}pre{{background:#141a30;padding:10px;white-space:pre-wrap}}img{{width:100%}}</style>
<h1><span>{verdict}</span> {html.escape(os.path.basename(path))}</h1><p>checked {time.strftime('%Y-%m-%d %H:%M')}</p>
<table>{rows}</table><h3>Frames</h3><img src="{html.escape(os.path.basename(strip))}"><h3>Numbers</h3><pre>{html.escape(json.dumps(facts, ensure_ascii=False, indent=1))}</pre>"""
    out = os.path.splitext(path)[0] + ".qc.html"
    open(out, "w", encoding="utf-8").write(doc)
    return out


def check_and_report(path, p=None):
    """File checks + the HTML report, printed as a one-line verdict. Returns True when there are no errors."""
    notes, info = check_file(path, p)
    out = report_html(path, notes, info)
    errors = [n for n in notes if n[0] == "ERROR"]
    print(f"  QC {'FAIL' if errors else 'PASS'}: {len(errors)} errors, {len(notes) - len(errors)} notes  -> {paths.rel(out)}")
    return not errors


def run(name, file=None):
    p = project.load(name)
    notes = project_checks(p)
    print(f"project {name}:")
    for level, text in notes:
        print(f"  {level:5} {text}")
    if not notes:
        print("  no problems")
    ok = not any(n[0] == "ERROR" for n in notes)
    if file:
        targets = [file]
    else:   # every finished video of this project that the build described (newest first), else the usual 16:9 file
        targets = sorted((f[:-8] + ".mp4" for f in glob.glob(os.path.join(paths.EXPORTS, name, "*.qc.json"))
                          if "_preview" not in f and os.path.exists(f[:-8] + ".mp4")), key=os.path.getmtime, reverse=True)
        targets = targets or [os.path.join(paths.EXPORTS, name, f"{name}_16x9.mp4")]
    for t in targets:
        if not os.path.exists(t):
            print(f"(no rendered video at {paths.rel(t)}: only project checks)")
            continue
        print(f"{paths.rel(t)}:")
        ok = check_and_report(t, p) and ok
    return ok
