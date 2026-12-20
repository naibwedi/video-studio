"""v0.13: brand look, archive, YouTube chapters, clips-story pieces (glints, accent lines, veil) and the lyric-panel short (no rendering)."""
import json, os, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import brand, fx, overlays, paths, project, textstyle, versions, youtube  # noqa: E402
from core.layouts import lyric_panel  # noqa: E402

LINES = [{"text": "ሃሌ ሉያ", "start": 30.0, "end": 34.0}, {"text": "ኦ ዝ መንክር", "start": 34.5, "end": 37.0},
         {"text": "ዘመን ዘይቁጸሮ", "start": 60.0, "end": 64.0}, {"text": "ኦ ዝ መንክር ወዕጹብ", "start": 64.5, "end": 68.0},
         {"text": "ሰብ ጥበብ", "start": 100.0, "end": 104.0}]


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = (paths.PROJECTS, paths.ARCHIVE)
        paths.PROJECTS = os.path.join(self.tmp.name, "projects")
        paths.ARCHIVE = os.path.join(self.tmp.name, "archive")
        self.make({})

    def make(self, extra, name="demo"):
        d = os.path.join(paths.PROJECTS, name)
        os.makedirs(os.path.join(d, "audio"), exist_ok=True)
        open(os.path.join(d, "audio", "s.wav"), "wb").write(b"x")
        raw = {"title": "ኦ ዝ መንክር ወዕጹብ · test", "audio": "audio/s.wav", "duration": 120, "subtitles": {"lines": LINES}, **extra}
        json.dump(raw, open(os.path.join(d, "project.json"), "w", encoding="utf-8"), ensure_ascii=False)

    def tearDown(self):
        paths.PROJECTS, paths.ARCHIVE = self.old
        self.tmp.cleanup()


class LookTests(Base):
    def test_brand_look_is_the_default_grade(self):
        p = project.load("demo")
        self.assertEqual(p["grade"]["vignette"], "navy")
        self.assertGreater(p["look"]["highlight_glow"], 0)

    def test_navy_vignette_png(self):
        out = brand.make_vignette(64, 36, (6, 13, 38, 255), os.path.join(self.tmp.name, "v.png"))
        from PIL import Image
        im = Image.open(out)
        self.assertEqual(im.size, (64, 36))
        self.assertEqual(im.getpixel((32, 17))[3], 0)        # clear in the middle
        self.assertGreater(im.getpixel((0, 0))[3], 100)      # dark navy at the corner


class ArchiveTests(Base):
    def test_archive_and_bring_back(self):
        project.archive("demo")
        self.assertFalse(os.path.exists(os.path.join(paths.PROJECTS, "demo")))
        self.assertEqual([a["name"] for a in project.archived()], ["demo"])
        self.make({})                                        # a new project took the name meanwhile
        self.assertEqual(project.unarchive("demo"), "demo-2")
        self.assertEqual(project.archived(), [])

    def test_unknown(self):
        with self.assertRaises(SystemExit):
            project.archive("nope")


class YouTubeTests(Base):
    def test_auto_chapters(self):
        ch = youtube.chapters(project.load("demo"))
        self.assertEqual(ch[0], (0.0, "ኦ ዝ መንክር ወዕጹብ"))
        self.assertEqual([t for t, _ in ch], [0.0, 30.0, 60.0, 100.0])

    def test_given_chapters_and_too_few(self):
        self.make({"chapters": [[0, "a"], [40, "b"], [80, "c"]]})
        self.assertEqual(youtube.chapters(project.load("demo")), [(0.0, "a"), (40.0, "b"), (80.0, "c")])
        self.make({"chapters": [[0, "a"], [5, "b"], [80, "c"]]})          # under 10 s apart: merged, then too few
        self.assertEqual(youtube.chapters(project.load("demo")), [])


class ClipsStoryTests(Base):
    def test_fx_clean_keeps_windows_and_glints(self):
        c = fx.clean({"dust": [[30, 40], [5, 1]], "glints": [12.345, 3]})
        self.assertEqual(c["dust"], [[30.0, 40.0]])
        self.assertEqual(c["glints"], [3.0, 12.35])
        self.assertEqual(fx.clean({"glints": "sections"})["glints"], "sections")

    def test_glints_at_sections(self):
        self.make({"fx": {"glints": "sections"}})
        self.assertEqual(fx.glint_times(project.load("demo")), [60.0, 100.0])

    def test_accent_lines_gold_in_prayer_style(self):
        self.make({"subtitles": {"lines": LINES, "style": {"preset": "prayer", "veil": True, "font": "bela-bereka"}}})
        p = project.load("demo")
        path = os.path.join(self.tmp.name, "s.ass")
        overlays.write_ass(p, "16x9", 1920, 1080, path)
        ass = open(path, encoding="utf-8").read()
        gold = [l for l in ass.splitlines() if l.startswith("Dialogue: 1") and "fscx108" in l]
        self.assertEqual(len(gold), 2)                       # the two lines with the title's first words
        self.assertEqual(textstyle.lyric_windows(LINES), [[30.0, 37.0], [60.0, 68.0], [100.0, 104.0]])

    def test_template_has_the_look(self):
        t = json.load(open(os.path.join(versions.TEMPLATES, "clips-story.json"), encoding="utf-8"))
        raw = versions.apply_template({"subtitles": {"lines": []}, "overlays": {}}, "clips-story", "x")
        self.assertEqual(raw["fx"]["glints"], "sections")
        self.assertEqual(raw["subtitles"]["style"]["preset"], "prayer")
        self.assertTrue(raw["intro"] and raw["credits"])
        self.assertEqual(t["crossfade"], raw["crossfade"])


class ShortTests(Base):
    def setUp(self):
        super().setUp()
        self.make({"layout": {"kind": "lyric-panel", "background": "audio/s.wav", "accent": ["ኦ ዝ መንክር"]}})

    def test_short_window_takes_the_chorus(self):
        p = project.load("demo")
        lyric_panel.setup(p, "9x16")
        a, b = lyric_panel.short_window(p)
        self.assertEqual(a, 29.0)
        self.assertTrue(30 <= b - a <= 60)
        self.assertEqual((lyric_panel.W, lyric_panel.H), (1080, 1920))
        lyric_panel.setup(p, "16x9")
        self.assertEqual((lyric_panel.W, lyric_panel.H), (1920, 1080))

    def test_text_change_keeps_the_picture(self):
        p = project.load("demo")
        lyric_panel.setup(p)
        s1, t1 = lyric_panel.scene_key(p), lyric_panel.text_key(p)
        p["subtitles"]["lines"][0]["text"] = "ሃሌ"
        self.assertEqual(lyric_panel.scene_key(p), s1)       # only the text layer is redrawn
        self.assertNotEqual(lyric_panel.text_key(p), t1)

    def test_crop_focus(self):
        import numpy as np
        a = np.zeros((100, 400, 3), np.uint8)
        c, x, y = lyric_panel.crop_aspect(a, 1.0, 0.1)
        self.assertEqual((c.shape[1], x), (100, 0))
        c, x, y = lyric_panel.crop_aspect(a, 1.0, 0.9)
        self.assertEqual(x, 300)


if __name__ == "__main__":
    unittest.main()
