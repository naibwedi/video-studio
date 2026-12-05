import os, subprocess, tempfile, unittest
from core import draft, media, paths


class MediaTest(unittest.TestCase):
    def test_photo_and_video_become_clips(self):
        tmp = tempfile.mkdtemp()
        old = (paths.STOCK, draft.TAGS)
        paths.STOCK, draft.TAGS = os.path.join(tmp, "stock"), os.path.join(tmp, "tags.json")
        try:
            from PIL import Image
            jpg = os.path.join(tmp, "My Church.jpg")
            Image.new("RGB", (600, 900), (200, 120, 40)).save(jpg)
            r = media.add(jpg, "My Church.jpg")
            self.assertEqual(r["id"], "9100001")
            self.assertEqual(r["kind"], "photo")
            self.assertAlmostEqual(r["dur"], 12, delta=0.5)
            vid = os.path.join(tmp, "v.mp4")
            subprocess.run([paths.ffmpeg(), "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=s=640x360:d=2:r=25", vid], check=True)
            r2 = media.add(vid, "v.mp4")
            self.assertEqual(r2["id"], "9100002")
            self.assertEqual(r2["kind"], "video")
            self.assertIn("mine", draft.load()["9100001"]["tags"])
            self.assertIn("church", draft.load()["9100001"]["tags"])
            with self.assertRaises(ValueError):
                media.add(jpg, "notes.txt")
        finally:
            paths.STOCK, draft.TAGS = old


if __name__ == "__main__":
    unittest.main()


class NextIdTest(unittest.TestCase):
    def test_pexels_numbers_do_not_move_my_range(self):
        tmp = tempfile.mkdtemp()
        old = paths.STOCK
        paths.STOCK = tmp
        try:
            for n in ("p20750080.mp4", "p9100003.mp4", "pb123.mp4"):
                open(os.path.join(tmp, n), "wb").close()
            self.assertEqual(media.next_id(), "9100004")
        finally:
            paths.STOCK = old
