"""Render a project to video.

Two stages, so small edits re-render fast:
  1. every shot is rendered once into its own graded segment and cached in .cache/segments (keyed by what is in it)
  2. a final pass joins the segments with cross-fades, adds logo / title / pop-ups / subtitles and the audio.
Change one shot -> only that segment is rendered again.
"""
import hashlib, json, os, subprocess, time
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
from . import brand, fonts, fx as fxm, overlays, paths, popup as popmod, textstyle
from .project import SIZES

STILL = (".png", ".jpg", ".jpeg", ".webp")
SEG_VERSION = "3"
VARIANTS = ("full", "nosubs", "video_only")


_GPU = None


def gpu_ok():
    """True if this PC can encode H.264 on the NVIDIA GPU (tested once with a tiny clip). STUDIO_ENCODER=cpu|gpu overrides."""
    global _GPU
    forced = os.environ.get("STUDIO_ENCODER", "").lower()
    if forced in ("cpu", "gpu"):
        return forced == "gpu"
    if _GPU is None:
        r = subprocess.run([paths.ffmpeg(), "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=256x256:d=0.2",
                            "-c:v", "h264_nvenc", "-f", "null", "-"], capture_output=True, text=True)
        _GPU = r.returncode == 0
    return _GPU


def vcodec(kind):
    """Encoder arguments. kind: 'segment' (near lossless, cached), 'final', 'preview'."""
    if gpu_ok():
        cq = {"segment": 14, "final": 19, "preview": 30}[kind]
        return ["-c:v", "h264_nvenc", "-preset", "p5" if kind != "preview" else "p1", "-rc", "vbr", "-cq", str(cq),
                "-b:v", "0", "-spatial-aq", "1"]
    cpu = {"segment": ["-preset", "veryfast", "-crf", "14"], "final": ["-preset", os.environ.get("STUDIO_PRESET", "faster"), "-crf", "19"],
           "preview": ["-preset", "ultrafast", "-crf", "28"]}[kind]
    return ["-c:v", "libx264"] + cpu


COLOR_TAGS = ["-colorspace", "bt709", "-color_trc", "bt709", "-color_primaries", "bt709", "-color_range", "tv"]   # so YouTube and players show the colours as graded


def publish(part, out):
    """Move a finished render into place. If a player has the old file open (Windows locks it), keep the old one
    and save the new one next to it as name-v2.mp4, -v3 ... instead of failing at the very end of a long build."""
    try:
        os.replace(part, out)
        return out
    except PermissionError:
        base, ext = os.path.splitext(out)
        k = 2
        while os.path.exists(f"{base}-v{k}{ext}"):
            k += 1
        alt = f"{base}-v{k}{ext}"
        os.replace(part, alt)
        print(f"  note: {os.path.basename(out)} is open in another program, so the new video was saved as {os.path.basename(alt)}")
        return alt


def write_manifest(out, p, W, H, **extra):
    """What `studio qc` needs to check this file: expected size, frames, source audio, where the logo is."""
    m = {"project": p["_name"], "width": W, "height": H, "fps": p["fps"], "duration": p["duration"],
         "frames": round(p["duration"] * p["fps"]), "audio": p["_audio"], "fade_in": p["fade_in"], "fade_out": p["fade_out"]}
    m.update({k: v for k, v in extra.items() if v is not None})
    json.dump(m, open(os.path.splitext(out)[0] + ".qc.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def run(args):
    subprocess.run([paths.ffmpeg(), "-y", "-loglevel", "error"] + args, check=True, cwd=paths.ROOT)


def grade_filter(g):
    parts = [f"eq=contrast={g['contrast']}:saturation={g['saturation']}:brightness={g['brightness']}"]
    if g.get("colorbalance"):
        parts.append("colorbalance=" + g["colorbalance"])
    if g.get("vignette") and g.get("vignette") != "navy":     # "navy" = the brand vignette, laid over the whole video in build()
        parts.append("vignette=PI/5")
    if g.get("grain"):
        parts.append(f"noise=alls={g['grain']}:allf=t")
    return ",".join(parts)


def segment(p, shot, L, W, H, vertical):
    """Render (or fetch from cache) one graded shot of length L seconds at W x H."""
    fps, g = p["fps"], p["grade"]
    src = shot["file"]
    st = os.stat(src)
    key = hashlib.sha1(json.dumps([SEG_VERSION, paths.rel(src), st.st_size, int(st.st_mtime), shot["start"], round(L, 3), shot["pan"],
                                   shot["motion"], shot.get("zoom"), shot.get("look"), shot.get("move"), p["fx"].get("glow"), W, H, fps, g], sort_keys=True).encode()).hexdigest()[:16]
    out = os.path.join(paths.CACHE, "segments", key + ".mp4")
    if os.path.exists(out):
        return out, True
    os.makedirs(os.path.dirname(out), exist_ok=True)
    still = src.lower().endswith(STILL)
    if still:
        inp = ["-loop", "1", "-t", f"{L:.3f}", "-i", paths.rel(src)]
        pre = f"[0:v]fps={fps},"
    else:
        inp = ["-ss", f"{shot['start']}", "-t", f"{L + 1:.3f}", "-i", paths.rel(src)]
        pre = f"[0:v]fps={fps},tpad=stop_mode=clone:stop_duration={L:.3f},trim=duration={L:.3f},setpts=PTS-STARTPTS,"   # a clip shorter than its shot holds its last frame
    pan, motion = shot["pan"], shot["motion"]
    if vertical:
        d = 0.0 if motion == "static" else 0.06
        x = f"(iw-ow)*({pan - d / 2:.3f}+{d}*t/{L:.3f})"
        # cover the frame whatever the clip's shape (a portrait clip narrower than W after scaling to H would break the crop)
        mv = f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,setsar=1,crop={W}:{H}:x='{x}':y='(ih-oh)/2'"
    elif shot.get("move") and not still and fxm.move_filter(shot["move"], W, H, L):
        mv = fxm.move_filter(shot["move"], W, H, L)
    elif still and motion != "static":
        z0, z1 = shot.get("zoom") or [1.04, 1.14]
        frames = int(L * fps) + 1
        mv = (f"scale=3840:2160:flags=lanczos,setsar=1,zoompan=z='{z0}+({z1}-{z0})*on/{frames}':"
              f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={fps}")
    elif motion == "static":
        mv = f"scale={W}:{H}:flags=lanczos,setsar=1"
    else:   # slow push-in drift
        sx, sy = int(W * 1.06) // 2 * 2, int(H * 1.06) // 2 * 2
        mv = (f"scale={sx}:{sy}:flags=lanczos,setsar=1,crop={W}:{H}:x='(iw-ow)*(0.2+0.6*t/{L:.3f})':"
              f"y='(ih-oh)*(0.3+0.4*t/{L:.3f})'")
    tmp = out + ".tmp.mp4"
    body = f"{pre}{mv},{grade_filter(g)}"
    if shot.get("look"):
        body += "," + fxm.look_filter(shot["look"])
    if p["fx"].get("glow"):
        body += "," + fxm.glow_filter(p["fx"]["glow"])
    run(inp + ["-filter_complex", f"{body},format=yuv420p[v]", "-map", "[v]", "-an",
               ] + vcodec("segment") + ["-pix_fmt", "yuv420p", "-r", str(fps), "-t", f"{L:.3f}", paths.rel(tmp)])
    os.replace(tmp, out)
    return out, False


def output_path(p, size_name, variant, preview):
    tag = {"full": "", "nosubs": "_nosubs", "video_only": "_VIDEO_only"}[variant] + ("_preview" if preview else "")
    d = os.path.join(paths.EXPORTS, p["_name"])
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, f"{p['_name']}_{size_name}{tag}.mp4")


def build(p, size_name, variant="full", preview=False):
    t0 = time.time()
    W0, H0 = SIZES[size_name]
    W, H = (W0 // 2, H0 // 2) if preview else (W0, H0)
    vertical = H0 > W0
    sfx = "v" if vertical else "h"
    fps, X, dur = p["fps"], p["crossfade"], p["duration"]
    shots = p["_shots"]
    if not shots:
        raise SystemExit("This project has no shots yet.")
    bdir = os.path.join(p["_dir"], "build")
    os.makedirs(bdir, exist_ok=True)

    cuts = [s["at"] for s in shots] + [dur]
    cuts[0] = 0.0
    n = len(shots)
    seg_len = [cuts[i + 1] - cuts[i] + (X / 2 if i in (0, n - 1) else X) for i in range(n)] if n > 1 else [dur]
    print(f"{p['_name']} {size_name} {variant}{' (preview)' if preview else ''}: {n} shots, {dur:.1f}s")

    # shots are independent, so render several at once (each goes to its own cache file)
    workers = max(1, min(int(os.environ.get("STUDIO_WORKERS", 3)), os.cpu_count() or 1))
    segs = [None] * n

    def one(i):
        f, cached = segment(p, shots[i], seg_len[i], W, H, vertical)
        segs[i] = f
        print(f"  shot {i + 1:2d}/{n}  {shots[i]['clip']:>10}  {'cached' if cached else 'rendered'}", flush=True)

    with ThreadPoolExecutor(workers) as pool:
        list(pool.map(one, range(n)))

    inputs = []
    for f in segs:
        inputs += ["-i", paths.rel(f)]
    nxt = n
    ov = p["overlays"]
    steps, idx = [], {}

    def add_input(args, name):
        nonlocal nxt
        inputs.extend(args)
        idx[name] = nxt
        nxt += 1

    def png(name, maker):
        path = os.path.join(bdir, f"{name}_{size_name}.png")
        maker(p, W0, H0, vertical, path)
        if preview:
            Image.open(path).resize((W, H), Image.LANCZOS).save(path)
        return paths.rel(path)

    loop = ["-loop", "1", "-t", f"{dur:.3f}", "-i"]
    intro = brand.intro_cfg(p)
    if intro:
        add_input(["-i", paths.rel(intro["clip"])], "intro")
    credits = brand.credits_cfg(p)
    if credits:
        add_input(loop + [png("credits", overlays.make_credits)], "credits")
    if ov.get("logo"):
        add_input(loop + [png("logo", overlays.make_logo)], "logo")
    if ov.get("title_card"):
        add_input(loop + [png("title", overlays.make_title)], "title")
    if ov.get("end_card"):
        add_input(loop + [png("end", overlays.make_end)], "end")
    popups = ov.get("popups") or []
    native = ov.get("popup_style", "native") == "native"
    popup_file = os.path.join(paths.LIBRARY, "overlays", f"popup_{sfx}.mov")
    if popups and not native and not os.path.exists(popup_file):
        print(f"  note: {paths.rel(popup_file)} is missing, so the subscribe pop-ups are skipped")
        popups = []
    ov = {**ov, "popups": popups}
    pop_cards = []
    if native:
        scale = W / W0
        for k, cfg in enumerate(popmod.normalize(p, popups)):
            a, b, cw, ch, x1, y = popmod.make(p, cfg, bdir, f"{size_name}{k}", vertical, W0, H0, scale)
            ia, ib = nxt, nxt + 1
            add_input(["-loop", "1", "-t", f"{dur:.3f}", "-i", paths.rel(a)], f"pa{k}")
            add_input(["-loop", "1", "-t", f"{dur:.3f}", "-i", paths.rel(b)], f"pb{k}")
            pop_cards.append((k, cfg, cw, x1, y))
    else:
        for k in range(len(popups)):
            add_input(["-i", paths.rel(popup_file)], f"popup{k}")
    with_audio = variant != "video_only"
    if with_audio:
        add_input(["-i", paths.rel(p["_audio"])], "audio")

    fx = []
    prev = "[0:v]"
    for k in range(1, n):
        fx.append(f"{prev}[{k}:v]xfade=transition={shots[k].get('transition', 'fade')}:duration={X}:offset={cuts[k] - X / 2:.3f}[x{k}]")
        prev = f"[x{k}]"

    pf = p["fx"]
    if pf.get("dust"):
        dust = fxm.dust_video(W, H, fps)
        add_input(["-stream_loop", "-1", "-i", paths.rel(dust)], "dust")
        when = "" if pf["dust"] is True else ":enable='" + "+".join(f"between(t,{a},{b})" for a, b in pf["dust"]) + "'"
        fx.append(f"{prev}format=gbrp[da];[{idx['dust']}:v]format=gbrp[db];[da][db]blend=all_mode=screen:all_opacity=0.55:shortest=1{when},format=yuv420p[dst]")
        prev = "[dst]"
    beats_t = []
    if pf.get("pulse"):
        try:
            from . import beats as _beats
            g = _beats.analyse(p["_name"])
            beats_t = [b for b in (g.get("downbeats") or g.get("beats", [])[::4]) if b < dur][:90]
        except Exception:
            beats_t = []
    light = fxm.light_expr(pf.get("flash") or [], beats_t, pf.get("pulse") or 0)
    if light:
        fx.append(f"{prev}eq=brightness='{light}':eval=frame[lit]")
        prev = "[lit]"

    gl = [t for t in fxm.glint_times(p) if 0.6 < t < dur - 0.6]
    if gl:
        gclip = fxm.glint_clip(W, H, fps)
        for k, t in enumerate(gl):
            add_input(["-i", paths.rel(gclip)], f"glint{k}")
            fx.append(f"[{idx[f'glint{k}']}:v]format=rgba,setpts=PTS+{t - 0.55:.3f}/TB[gk{k}]")
            fx.append(f"{prev}[gk{k}]overlay=format=auto:eof_action=pass[gl{k}]")
            prev = f"[gl{k}]"
    st_sub = textstyle.clean(p["subtitles"].get("style"))
    if st_sub["veil"] and variant == "full" and p["subtitles"]["enabled"] and p["subtitles"]["lines"]:
        vpath = os.path.join(bdir, f"veil_{size_name}.png")
        overlays.make_veil(W, H, vertical, vpath)
        add_input(loop + [paths.rel(vpath)], "veil")
        on = "+".join(f"between(t,{a - 0.3:.2f},{b + 0.3:.2f})" for a, b in textstyle.lyric_windows(p["subtitles"]["lines"]))
        fx.append(f"{prev}[{idx['veil']}:v]overlay=format=auto:enable='{on}'[vlo]")
        prev = "[vlo]"

    hg = float((p.get("look") or {}).get("highlight_glow") or 0)
    if hg > 0:
        fx.append(brand.highlight_glow(prev, "[hgo]", hg))
        prev = "[hgo]"
    if p["grade"].get("vignette") == "navy":
        vpath = brand.make_vignette(W, H, brand.navy(p), os.path.join(bdir, f"vignette_{size_name}.png"))
        add_input(loop + [paths.rel(vpath)], "vig")
        fx.append(f"{prev}[{idx['vig']}:v]overlay=format=auto[vgo]")
        prev = "[vgo]"

    if "intro" in idx:     # the brand intro plays over the start and fades into the video
        L0, fd = float(intro["length"]), float(intro["fade"])
        fx.append(f"[{idx['intro']}:v]scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=0x060D26,"
                  f"setsar=1,fps={fps},format=yuva420p,trim=duration={L0:.3f},fade=t=out:st={L0 - fd:.3f}:d={fd}:alpha=1[intro]")
        fx.append(f"{prev}[intro]overlay=eof_action=pass:format=auto[introv]")
        prev = "[introv]"

    layers = []
    if "credits" in idx:
        wins = credits["show"]
        fx.append(f"[{idx['credits']}:v]format=rgba,split={len(wins)}" + "".join(f"[cr{k}]" for k in range(len(wins))) if len(wins) > 1
                  else f"[{idx['credits']}:v]format=rgba[cr0]")
        for k, (a, b) in enumerate(wins):
            fx.append(f"[cr{k}]fade=t=in:st={a:.2f}:d=1.5:alpha=1,fade=t=out:st={b - 1.2:.2f}:d=1.2:alpha=1[crw{k}]")
            layers.append(f"crw{k}")
    if "logo" in idx:
        c = ov["logo"]
        f = f"format=rgba,fade=t=in:st={c['in']}:d=1.0:alpha=1"
        if c.get("out"):
            f += f",fade=t=out:st={c['out']}:d={c.get('fade_out', 0.8)}:alpha=1"
        fx.append(f"[{idx['logo']}:v]{f}[lg]")
        layers.append("lg")
    if "title" in idx:
        c = ov["title_card"]
        fx.append(f"[{idx['title']}:v]format=rgba,fade=t=in:st={c['in']}:d=1.2:alpha=1,"
                  f"fade=t=out:st={c['out'] - 1.5}:d=1.5:alpha=1[tt]")
        layers.append("tt")
    if "end" in idx:
        c = ov["end_card"]
        fx.append(f"[{idx['end']}:v]format=rgba,fade=t=in:st={c['in']}:d=1.8:alpha=1[en]")
        layers.append("en")
    for k, start in enumerate([] if native else popups):
        fx.append(f"[{idx[f'popup{k}']}:v]format=rgba{',scale=%d:%d' % (W, H) if preview else ''},setpts=PTS+{start}/TB[pp{k}]")
        layers.append(f"pp{k}")
    native_layers = []
    for k, cfg, cw, x1, y in pop_cards:
        pa0, pa1 = cfg["at"], cfg["at"] + cfg["dur"]
        xe = popmod.x_expr(pa0, pa1, cw, x1)
        native_layers.append((f"[{idx[f'pa{k}']}:v]", xe, y, f"between(t,{pa0},{pa0 + cfg['click']})"))
        native_layers.append((f"[{idx[f'pb{k}']}:v]", xe, y, f"between(t,{pa0 + cfg['click']},{pa1})"))
    cur = prev
    for j, lay in enumerate(layers):
        nm = f"[o{j}]"
        extra = ":eof_action=pass" if lay.startswith("pp") else ""
        fx.append(f"{cur}[{lay}]overlay=0:0:format=auto{extra}{nm}")
        cur = nm

    for src, xe, y, en in native_layers:
        nm = f"[o{len(layers) + native_layers.index((src, xe, y, en))}]"
        fx.append(f"{cur}{src}overlay=x='{xe}':y={y}:enable='{en}':eval=frame:format=auto{nm}")
        cur = nm

    subs_on = variant == "full" and p["subtitles"]["enabled"] and p["subtitles"]["lines"]
    tail = ""
    if subs_on:
        ass = os.path.join(bdir, f"subs_{size_name}.ass")
        overlays.write_ass(p, size_name, W0, H0, ass)
        fdir = fonts.render_dir(textstyle.clean(p["subtitles"].get("style"))["font"]).replace("\\", "/").replace(":", "\\:")
        tail = f"ass={paths.rel(ass)}:fontsdir='{fdir}',"
    fx.append(f"{cur}{tail}fade=t=in:st=0:d={p['fade_in']},fade=t=out:st={dur - p['fade_out']:.2f}:d={p['fade_out']}[vout]")
    if with_audio:
        fx.append(f"[{idx['audio']}:a]atrim=0:{dur:.3f},asetpts=PTS-STARTPTS,afade=t=in:st=0:d={p['audio_fade_in']},"
                  f"afade=t=out:st={dur - p['audio_fade_out']:.2f}:d={p['audio_fade_out']}[aout]")
    overlays.write_srt(p, os.path.join(bdir, "lyrics.srt"))

    script = os.path.join(bdir, f"filter_{size_name}_{variant}.txt")
    open(script, "w", encoding="utf-8").write(";\n".join(fx))
    out = output_path(p, size_name, variant, preview)
    enc = vcodec("preview" if preview else "final")
    audio = ["-map", "[aout]", "-c:a", "aac", "-b:a", "256k"] if with_audio else []
    part = out + ".part.mp4"
    run(inputs + ["-/filter_complex", paths.rel(script), "-map", "[vout]"] + audio +
        ["-t", f"{dur:.3f}"] + enc + ["-pix_fmt", "yuv420p", "-r", str(fps)] + COLOR_TAGS +
        ["-movflags", "+faststart", paths.rel(part)])
    out = publish(part, out)
    write_manifest(out, p, W, H, logo_png=os.path.join(bdir, f"logo_{size_name}.png") if "logo" in idx else None,
                   logo_in=(ov.get("logo") or {}).get("in"), logo_out=(ov.get("logo") or {}).get("out"), subs=bool(subs_on), preview=preview)
    print(f"  wrote {paths.rel(out)}  ({time.time() - t0:.0f}s)")
    return out
