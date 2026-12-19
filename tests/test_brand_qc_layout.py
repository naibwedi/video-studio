"""Brand kit, the export checks and the lyric-panel layout settings (fast: no rendering)."""
import json, os, sys, tempfile, unittest
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import brand, layouts, paths, project, qc, render  # noqa: E402

LINES = [{"text": "ሃሌ ሉያ", "start": 30.0, "end": 34.0}, {"text": "ኦ ዝ መንክር", "start": 34.0, "end": 37.0},
         {"text": "ሃሌ ሉያ", "start": 90.0, "end": 95.0}]


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = paths.PROJECTS
        paths.PROJECTS = self.tmp.name
        self.make({})

    def make(self, extra, name="demo"):
        d = os.path.join(self.tmp.name, name)
        os.makedirs(os.path.join(d, "audio"), exist_ok=True)
        open(os.path.join(d, "audio", "s.wav"), "wb").write(b"x")
        open(os.path.join(d, "bg.png"), "wb").write(b"x")
        raw = {"audio": "audio/s.wav", "duration": 120, "subtitles": {"lines": LINES}, **extra}
        json.dump(raw, open(os.path.join(d, "project.json"), "w", encoding="utf-8"), ensure_ascii=False)

    def tearDown(self):
        paths.PROJECTS = self.old
        self.tmp.cleanup()


class BrandTests(Base):
    def test_kit_fills_project_defaults(self):
        kit = brand.load()
        p = project.load("demo")
        self.assertEqual(p["channel"], kit["channel"])
        self.assertEqual(p["overlays"]["logo"]["image"], kit["logo"]["image"])
        self.assertFalse(p["intro"])                     # the intro is opt-in per project

    def test_project_overrides_and_opt_out(self):
        self.make({"overlays": {"logo": {"in": 2.0}}, "channel": {"name": "x", "handle": "@x"}})
        p = project.load("demo")
        self.assertEqual(p["overlays"]["logo"]["in"], 2.0)
        self.assertEqual(p["overlays"]["logo"]["image"], brand.load()["logo"]["image"])   # rest of the logo still from the kit
        self.assertEqual(p["channel"]["name"], "x")
        self.make({"brand": False})
        self.assertEqual(project.load("demo")["overlays"]["logo"]["in"], project.DEFAULTS["overlays"]["logo"]["in"])

    def test_credits_avoid_the_lyrics(self):
        self.make({"credits": {"items": [["Singer", "A"], ["Studio", "B"], ["Empty", ""]]}})
        p = project.load("demo")
        cr = brand.credits_cfg(p)
        self.assertEqual([r for r, _ in cr["items"]], ["Singer", "Studio"])          # empty names left out
        for a, b in cr["show"]:
            for ln in LINES:
                self.assertFalse(ln["start"] < b and ln["end"] > a, (a, b, ln))
        self.assertEqual(cr["show"][0][0], 3.0)

    def test_no_credits_unless_asked(self):
        self.assertIsNone(brand.credits_cfg(project.load("demo")))


class QcTests(Base):
    def test_credits_over_bottom_lyrics_is_flagged(self):
        self.make({"credits": {"items": [["Singer", "A"]], "show": [[29, 40]]}})
        notes = qc.project_checks(project.load("demo"))
        self.assertTrue(any("credits bar" in t for _, t in notes))

    def test_glyph_check_finds_missing_letters(self):
        rare = LINES + [{"text": "\u2d80\u1380", "start": 100.0, "end": 101.0}]    # Ethiopic Extended letters Bela Bereka lacks
        self.make({"subtitles": {"lines": rare, "style": {"font": "bela-bereka"}}})
        notes = qc.glyph_checks(project.load("demo"))
        self.assertTrue(notes and "U+2D80" in notes[0][1])
        self.make({"subtitles": {"lines": LINES, "style": {"font": "bela-bereka"}}})
        self.assertEqual(qc.glyph_checks(project.load("demo")), [])

    def test_publish_keeps_a_locked_file(self):
        d = tempfile.mkdtemp(dir=self.tmp.name)
        out, part = os.path.join(d, "v.mp4"), os.path.join(d, "v.mp4.part.mp4")
        open(part, "w").write("new")
        self.assertEqual(render.publish(part, out), out)
        open(part, "w").write("newer")
        real = os.replace
        calls = []

        def locked(a, b):
            if b == out and not calls:
                calls.append(1)
                raise PermissionError(b)
            return real(a, b)
        os.replace = locked
        try:
            got = render.publish(part, out)
        finally:
            os.replace = real
        self.assertEqual(os.path.basename(got), "v-v2.mp4")
        self.assertEqual(open(out).read(), "new")


class LayoutTests(Base):
    def test_shot_projects_have_no_layout(self):
        self.assertIsNone(layouts.get(project.load("demo")))

    def test_lyric_panel_defaults(self):
        self.make({"title": "ኦ ዝ መንክር · ልደት", "intro": True, "layout": {"kind": "lyric-panel", "background": "bg.png"}})
        p = project.load("demo")
        lay = layouts.get(p)
        c = lay.config(p)
        self.assertEqual(c["title"], "ኦ ዝ መንክር")
        self.assertEqual(c["visualizer"]["start"], brand.load()["intro"]["length"] + 1.5)
        self.assertEqual(len(p["_shots"]), 1)                       # the background shows in the editor as one shot
        for a, b in c["cards"]:                                     # title cards sit where no lyric is sung
            for ln in LINES:
                self.assertFalse(ln["start"] < b and ln["end"] > a)

    def test_unknown_layout(self):
        self.make({"layout": {"kind": "nope"}})
        with self.assertRaises(SystemExit):
            layouts.get(project.load("demo"))

    def test_mixed_script_words(self):
        from core.layouts import lyric_panel as L
        self.assertTrue(L.ethiopic("ልደት"))
        self.assertFalse(L.ethiopic("CHRISTMAS"))
        self.assertEqual(L.crop169(np.zeros((100, 300, 3))).shape[:2], (100, 178))


if __name__ == "__main__":
    unittest.main()
