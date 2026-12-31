"""Integration tests with real ffmpeg: encoding, export checks, 4K and failed renders."""
import tempfile, unittest
from pathlib import Path
from helpers import HAVE_FFMPEG, clip
import captions, finalize_export, media, validate_export


def failed(path, seconds=6, **kw):
    return [n for n, ok, _ in validate_export.check(str(path), seconds, **kw) if not ok]


@unittest.skipUnless(HAVE_FFMPEG, "ffmpeg not installed")
class Export(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_good_render_passes(self):
        out = self.d / "final.mp4"
        info = finalize_export.finalize(clip(self.d / "m.mp4"), out, 6)
        self.assertTrue(info["native"])
        self.assertEqual(failed(out), [])

    def test_native_4k_with_burned_captions(self):
        out = self.d / "final.mp4"
        overlay = captions.ass([{"start": 0.5, "end": 3, "text": "four k", "words": []}], 2160, 3840)
        info = finalize_export.finalize(clip(self.d / "m.mp4", 5, size="2160x3840"), out, 5, 24, 2160, 3840, overlay=overlay)
        self.assertTrue(info["native"])
        self.assertEqual(media.picture(out)[:2], (2160, 3840))
        self.assertEqual(failed(out, 5, width=2160, height=3840), [])

    def test_upscaling_is_refused_and_never_called_native(self):
        source = clip(self.d / "m.mp4", 5)
        with self.assertRaises(media.MediaError):
            finalize_export.finalize(source, self.d / "f.mp4", 5, 30, 2160, 3840)
        self.assertFalse(finalize_export.finalize(source, self.d / "f.mp4", 5, 30, 2160, 3840, allow_upscale=True)["native"])

    def test_stretching_is_refused(self):
        with self.assertRaises(media.MediaError):
            finalize_export.finalize(clip(self.d / "m.mp4", size="640x360"), self.d / "f.mp4", 6)

    def test_defects_are_caught(self):
        self.assertIn("resolution 1080x1920", failed(clip(self.d / "a.mp4", size="720x1280")))
        self.assertIn("frame rate", failed(clip(self.d / "b.mp4", rate=15)))
        self.assertIn("streams match the production mode", failed(clip(self.d / "c.mp4", audio=False)))
        self.assertIn("streams match the production mode", failed(clip(self.d / "c2.mp4"), silent=True))
        self.assertIn("video length", failed(clip(self.d / "d.mp4", seconds=4)))
        self.assertIn("no black gap", failed(clip(self.d / "e.mp4", source="color=c=black")))
        self.assertIn("no frozen stretch", failed(clip(self.d / "f.mp4", source="color=c=red")))
        self.assertIn("no silent gap", failed(clip(self.d / "g.mp4", tone="anullsrc=r=48000")))

    def test_corrupt_and_missing(self):
        bad = self.d / "bad.mp4"
        bad.write_bytes(b"not a video")
        self.assertTrue(failed(bad))
        self.assertTrue(failed(self.d / "none.mp4"))

    def test_failed_render_keeps_the_old_file(self):
        out = self.d / "final.mp4"
        out.write_bytes(b"previous good export")
        for source in (self.d / "missing.mp4", clip(self.d / "s.mp4", tone="anullsrc=r=48000"), clip(self.d / "k.mp4", source="color=c=black")):
            with self.assertRaises(media.MediaError):
                finalize_export.finalize(source, out, 6)
        self.assertEqual(out.read_bytes(), b"previous good export")
        self.assertEqual(list(self.d.glob(".rendering-*")), [])

    def test_subprocess_failure_is_reported(self):
        for args in (["ffmpeg", "-i", "nothing-here"], ["no-such-program"]):
            with self.assertRaises(media.MediaError):
                media.run(args)
