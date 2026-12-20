"""video-studio command line.   python studio.py --help"""
import argparse, json, os, shutil, sys

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

from core import beats, layouts, clipsearch, draft, edits, paths, project, qc, render, smartcrop, stock, teaser, thumb, tools, youtube

paths.load_env()


def sizes_for(p, size):
    return p["sizes"] if size in (None, "all") else [size]


def cmd_list(a):
    for d in sorted(os.listdir(paths.PROJECTS)):
        if os.path.exists(project.json_path(d)):
            p = project.load(d)
            print(f"{d:20} {p['duration']:6.1f}s  {len(p['_shots'])} shots  {len(p['subtitles']['lines'])} lyric lines  {p['title']}")


def cmd_build(a):
    p = project.load(a.project)
    lay = layouts.get(p)
    if lay:   # a whole-video layout (e.g. lyric-panel) renders the video itself
        for size in sizes_for(p, a.size):
            out = lay.build(p, size, preview=a.preview, t_from=a.t_from, t_to=a.t_to)
            if out and not a.no_qc:
                qc.check_and_report(out, p)
        return
    if a.t_from is not None or a.t_to is not None:
        sys.exit("--from/--to work with layouts only; use --preview for a quick draft of a shot-based video")
    for size in sizes_for(p, a.size):
        for variant in (render.VARIANTS if a.variant == "all" else [a.variant]):
            out = render.build(p, size, variant, preview=a.preview)
            if a.no_qc:
                tools.check(out)
            else:
                qc.check_and_report(out, p)


def cmd_check(a):
    ok = all([tools.check(f) for f in a.files])
    sys.exit(0 if ok else 1)


def cmd_pack(a):
    tools.pack(project.load(a.project))


def cmd_fetch(a):
    files = stock.fetch(a.query, a.count, a.orientation, a.source)
    out = os.path.join(paths.EXPORTS, "_sheets", a.query.replace(" ", "_") + ".png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    print("choosing sheet ->", paths.rel(stock.sheet(files, out)))


def cmd_fetch_ids(a):
    files = stock.fetch_ids(a.ids)
    if files and a.sheet:
        out = os.path.join(paths.EXPORTS, "_sheets", "ids.png")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        print("choosing sheet ->", paths.rel(stock.sheet(files, out)))


def cmd_sheet(a):
    import glob
    files = sorted(glob.glob(os.path.join(paths.STOCK, "p*.mp4")))
    if a.ids:
        files = [paths.stock_path(i) for i in a.ids]
    files = files[a.skip:a.skip + a.count]
    out = os.path.join(paths.EXPORTS, "_sheets", f"library_{a.skip}.png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    print("sheet ->", paths.rel(stock.sheet(files, out)))


def cmd_tap(a):
    tools.tap_html(project.load(a.project))


def cmd_import_srt(a):
    tools.import_srt(a.project, a.srt)


def cmd_swap(a):
    tools.swap(a.project, a.at, a.clip, a.start, a.pan)


def cmd_shots(a):
    p = project.load(a.project)
    cuts = [s["at"] for s in p["_shots"]] + [p["duration"]]
    for i, s in enumerate(p["_shots"]):
        print(f"{cuts[i]:7.1f} - {cuts[i + 1]:6.1f}  {s['clip']:>10}  start={s['start']:<5} pan={s['pan']}")


def cmd_draft(a):
    draft.draft(a.project, per_line=a.per_line, max_people=2 if a.people else 1, intro=a.intro, outro=a.outro,
                theme=a.theme, seed=a.seed, dry=a.dry)


def cmd_tag(a):
    if a.action == "add":
        info = draft.add_tag(a.id, " ".join(a.words), people=a.people)
        print(f"{a.id}: people={info['people']} tags={' '.join(info['tags'])}")
    else:
        for cid, info in draft.find(([a.id] if a.id else []) + (a.words or [])):
            print(f"{cid:>10}  people={info['people']}  {' '.join(info['tags'])}")


def cmd_thumb(a):
    p = project.load(a.project)
    times = [float(t) for t in a.at.split(",")] if a.at else None
    thumb.run(p, times, a.text, a.sub, a.preview)


def cmd_export(a):
    """Everything for one video in one go: both sizes with sound, the silent CapCut set (video + MP3 + SRT), thumbnails and the YouTube text."""
    p = project.load(a.project)
    for size in ([a.size] if getattr(a, "size", None) else p["sizes"]):
        tools.check(render.build(p, size, "full"))
    tools.pack(p)
    p = project.load(a.project)
    thumb.run(p, None, None, None, False)
    path, _ = youtube.make(a.project)
    print("youtube pack ->", paths.rel(path))
    print("export finished: see", paths.rel(os.path.join(paths.EXPORTS, a.project)))


def cmd_youtube(a):
    path, text = youtube.make(a.project, a.at)
    print(text)
    print("saved ->", paths.rel(path))


def cmd_beats(a):
    b = beats.analyse(a.project)
    print(f"{b['bpm']} bpm, {len(b['beats'])} beats, {len(b['downbeats'])} bars")
    print("bar starts:", ", ".join(f"{t:.1f}" for t in b["downbeats"][:24]), "...")


def cmd_index(a):
    if not clipsearch.available():
        sys.exit("Search by meaning needs:  pip install -r requirements-ai.txt")
    n = clipsearch.build(print)
    print(f"indexed {n} new clips")


def cmd_crop(a):
    edits.edit(a.project, lambda doc: print(smartcrop.auto_pan(doc, a.project)))


def cmd_teaser(a):
    p = project.load(a.project)
    segs = teaser.parse_segments(a.segments) if a.segments else None
    for size in sizes_for(p, a.size):
        out = teaser.build(p, size, segs, a.preview)
        tools.check(out)


def cmd_qc(a):
    sys.exit(0 if qc.run(a.project, a.file) else 1)


def cmd_ui(a):
    from core import server
    server.serve(a.port, not a.no_open)


def cmd_mcp(a):
    if a.project:
        os.environ["STUDIO_PROJECT"] = a.project
    from core import mcp_server
    mcp_server.serve()


def cmd_mcp_config(a):
    py, script = sys.executable, os.path.join(paths.ROOT, "studio.py")
    print(json.dumps({"mcpServers": {"studio": {"command": py, "args": [script, "mcp"] + (["--project", a.project] if a.project else [])}}}, indent=2))
    print()
    print("For Claude Code, run this once:")
    print(f'  claude mcp add studio -- "{py}" "{script}" mcp')


def cmd_align(a):
    from core import align
    r = align.align(a.project, dry=a.dry, log=lambda m: print(m, flush=True))
    print()
    print(f"sung from {r['sung'][0]:.1f}s to {r['sung'][1]:.1f}s, {r['valleys']} quiet gaps found, method: {r['method']}, clarity {r['clarity']:.2f} (1 = very sure, below 0.4 = check by ear)")
    for i, l in enumerate(r["lines"], 1):
        o, n = l["old"], l["new"]
        print(f"{i:2d}  was {o[0]:6.2f}-{o[1]:6.2f}   now {n[0]:6.2f}-{n[1]:6.2f}   {l['text'][:40]}")
    print("(dry run, nothing written)" if a.dry else "written to the project")


def cmd_archive(a):
    if a.restore:
        print("restored ->", project.unarchive(a.project))
    elif a.project:
        print("archived ->", paths.rel(project.archive(a.project)))
    else:
        for x in project.archived():
            print(f"{x['name']:40s} {x['title']}")


def cmd_doctor(a):
    tools.doctor()


def cmd_new(a):
    d = project.project_dir(a.name)
    if os.path.exists(d):
        sys.exit(f"projects/{a.name} already exists")
    os.makedirs(os.path.join(d, "audio"))
    audio = os.path.join("audio", os.path.basename(a.audio))
    shutil.copy(a.audio, os.path.join(d, audio))
    raw = {"title": a.title or a.name, "audio": audio, "sizes": ["16x9", "9x16"],
           "subtitles": {"lines": [{"text": "first lyric line", "start": 0.0, "end": 5.0}]},
           "intro": True, "credits": True,
           "overlays": {
                        "title_card": {"text": a.title or a.name, "subtitle": "", "in": 7.5, "out": 13.0}},
           "shots": [{"at": 0, "clip": "6988904", "start": 2}]}
    json.dump(raw, open(project.json_path(a.name), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"created projects/{a.name}/project.json - edit it, then: python studio.py build {a.name} --preview")


def main():
    ap = argparse.ArgumentParser(description="video-studio: build lyric / teaser videos from a project.json")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="list projects").set_defaults(f=cmd_list)

    s = sub.add_parser("build", help="render a project")
    s.add_argument("project")
    s.add_argument("--size", choices=["16x9", "9x16", "all"], default="all")
    s.add_argument("--variant", choices=["full", "nosubs", "video_only", "all"], default="full",
                   help="full = sound + subtitles; nosubs = sound only; video_only = silent, no subtitles")
    s.add_argument("--preview", action="store_true", help="half size, fast draft")
    s.add_argument("--no-qc", action="store_true", help="skip the automatic quality check of the finished file")
    s.add_argument("--from", dest="t_from", type=float, help="layouts only: render just this part, from this second ...")
    s.add_argument("--to", dest="t_to", type=float, help="... to this second (full quality, for checking a look quickly)")
    s.set_defaults(f=cmd_build)

    s = sub.add_parser("check", help="test videos for decode errors")
    s.add_argument("files", nargs="+")
    s.set_defaults(f=cmd_check)

    s = sub.add_parser("pack", help="CapCut set: silent video + MP3 + SRT")
    s.add_argument("project")
    s.set_defaults(f=cmd_pack)

    s = sub.add_parser("fetch", help="search Pexels, download clips, make a choosing sheet (needs PEXELS_API_KEY)")
    s.add_argument("query")
    s.add_argument("--count", type=int, default=12)
    s.add_argument("--orientation", default="landscape", choices=["landscape", "portrait", "square"])
    s.add_argument("--source", default="auto", choices=["auto", "pexels", "pixabay"])
    s.set_defaults(f=cmd_fetch)

    s = sub.add_parser("fetch-ids", help="download Pexels clips by id, no key needed (id or id:fps)")
    s.add_argument("ids", nargs="+")
    s.add_argument("--sheet", action="store_true")
    s.set_defaults(f=cmd_fetch_ids)

    s = sub.add_parser("sheet", help="contact sheet of clips already in the library")
    s.add_argument("--ids", nargs="*")
    s.add_argument("--skip", type=int, default=0)
    s.add_argument("--count", type=int, default=30)
    s.set_defaults(f=cmd_sheet)

    s = sub.add_parser("shots", help="show the shot list of a project")
    s.add_argument("project")
    s.set_defaults(f=cmd_shots)

    s = sub.add_parser("swap", help="change the clip of the shot at a time:  swap gundi --at 17 --clip 6988904")
    s.add_argument("project")
    s.add_argument("--at", required=True, help="seconds, or L3 / L3m (line 3 start / middle)")
    s.add_argument("--clip", required=True)
    s.add_argument("--start", type=float)
    s.add_argument("--pan", type=float)
    s.set_defaults(f=cmd_swap)

    s = sub.add_parser("tap", help="make the tap-sync page for exact subtitle times")
    s.add_argument("project")
    s.set_defaults(f=cmd_tap)

    s = sub.add_parser("import-srt", help="load tapped subtitle times into the project")
    s.add_argument("project")
    s.add_argument("srt")
    s.set_defaults(f=cmd_import_srt)

    s = sub.add_parser("draft", help="write a first shot list from the lyric lines and the tagged clip library")
    s.add_argument("project")
    s.add_argument("--theme", help='words such as "repentance candle rain" (or set "theme" in project.json)')
    s.add_argument("--per-line", type=int, default=2, choices=[1, 2, 3])
    s.add_argument("--intro", type=int, default=3, help="shots before the first lyric line")
    s.add_argument("--outro", type=int, default=3, help="shots after the last lyric line")
    s.add_argument("--people", action="store_true", help="allow clips with visible faces")
    s.add_argument("--seed", type=int, default=0, help="change for a different pick")
    s.add_argument("--dry", action="store_true", help="show the plan, write nothing")
    s.set_defaults(f=cmd_draft)

    s = sub.add_parser("tag", help="tag library clips:  tag add 123 \"candle dark\" --people 0   |   tag find candle")
    s.add_argument("action", choices=["add", "find"])
    s.add_argument("id", nargs="?")
    s.add_argument("words", nargs="*")
    s.add_argument("--people", type=int, default=0, choices=[0, 1, 2])
    s.set_defaults(f=cmd_tag)

    s = sub.add_parser("thumb", help="YouTube thumbnails (1280x720) from the finished video")
    s.add_argument("project")
    s.add_argument("--at", help="seconds, comma separated (default: three spots)")
    s.add_argument("--text")
    s.add_argument("--sub")
    s.add_argument("--preview", action="store_true")
    s.set_defaults(f=cmd_thumb)

    s = sub.add_parser("teaser", help="cut a ~50 s teaser from the finished video")
    s.add_argument("project")
    s.add_argument("--size", choices=["16x9", "9x16", "all"], default="all")
    s.add_argument("--segments", help='e.g. "17-31,70-84,110-122"')
    s.add_argument("--preview", action="store_true")
    s.set_defaults(f=cmd_teaser)

    s = sub.add_parser("qc", help="quality check: project, then every finished video (frames, sync, logo, colour, loudness); writes <video>.qc.html")
    s.add_argument("project")
    s.add_argument("--file", help="video to check (default: exports/<project>/<project>_16x9.mp4)")
    s.set_defaults(f=cmd_qc)

    s = sub.add_parser("ui", help="open the dashboard in your browser (only this PC can see it)")
    s.add_argument("--port", type=int, default=8765)
    s.add_argument("--no-open", action="store_true", help="do not open the browser")
    s.set_defaults(f=cmd_ui)

    s = sub.add_parser("mcp", help="run the MCP server so Claude can edit your videos (used by the editor; also for Claude Code)")
    s.add_argument("--project", help="tie the session to one video")
    s.set_defaults(f=cmd_mcp)

    s = sub.add_parser("mcp-config", help="print the MCP settings for Claude Code")
    s.add_argument("--project")
    s.set_defaults(f=cmd_mcp_config)

    s = sub.add_parser("youtube", help="YouTube upload pack: title, description with chapters and credits, tags, the .srt and a thumbnail")
    s.add_argument("project")
    s.add_argument("--at", type=float, help="second of the finished video to use for the thumbnail")
    s.set_defaults(f=cmd_youtube)

    s = sub.add_parser("align", help="time the lyric lines from the singing (separates the voice with demucs; first run downloads a model)")
    s.add_argument("project")
    s.add_argument("--dry", action="store_true", help="show the new times without writing them")
    s.set_defaults(f=cmd_align)

    for nm, fn, hp in (("export", cmd_export, "build everything for a video: both sizes, CapCut set, thumbnails, YouTube text"),
                       ("beats", cmd_beats, "find the tempo and beats of the song"),
                       ("crop", cmd_crop, "set the 9:16 crop of every shot to follow what stands out")):
        sub.add_parser(nm, help=hp).add_argument("project")
        sub.choices[nm].set_defaults(f=fn)
    sub.choices["export"].add_argument("--size", choices=["16x9", "9x16"], help="export only this size (default: both)")
    sub.add_parser("index", help="index the footage library for search by meaning (first run downloads a model)").set_defaults(f=cmd_index)

    s = sub.add_parser("archive", help="put a project away (moved to archive/, nothing deleted); --restore brings it back; no name lists them")
    s.add_argument("project", nargs="?")
    s.add_argument("--restore", action="store_true")
    s.set_defaults(f=cmd_archive)

    sub.add_parser("doctor", help="check the setup").set_defaults(f=cmd_doctor)

    s = sub.add_parser("new", help="start a new project from a song")
    s.add_argument("name")
    s.add_argument("audio", help="path to the song (wav/mp3)")
    s.add_argument("--title")
    s.set_defaults(f=cmd_new)

    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
