"""Whole-video layouts: a design that renders the entire video itself instead of joining shots.

A project opts in with  "layout": {"kind": "lyric-panel", ...}  in project.json; `studio build` then calls the layout.
Lyrics, timing, title, brand (logo, intro, credits) and audio still come from the normal project fields,
so the editor, auto-timing and QC work the same way.
"""
import importlib

KINDS = {"lyric-panel": "lyric_panel"}    # kind -> module in this folder (imported only when used)


def get(p):
    lay = p.get("layout") or {}
    kind = lay.get("kind")
    if not kind:
        return None
    if kind not in KINDS:
        raise SystemExit(f"Unknown layout '{kind}'. Known: {', '.join(KINDS)}")
    return importlib.import_module(f".{KINDS[kind]}", __name__)
