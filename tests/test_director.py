import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import lib, route, validate_project as vp

ENV = {"ffmpeg": True, "ffprobe": True, "node": True, "npx": True, "say": True, "blender": False, "premiere": False,
       "after_effects": False, "resolve": False, "final_cut": False, "manim": False,
       "ELEVENLABS_API_KEY": False, "FAL_KEY": False, "HEYGEN_API_KEY": False}
lib.installed = lambda name: True  # routing tests do not depend on the machine


class Routing(unittest.TestCase):
    def check(self, text, style, seconds):
        p = route.plan(text, env=ENV)
        self.assertEqual((p["style"], p["duration_s"]), (style, seconds))
        self.assertTrue(p["engine"])
        for stage in ("render", "qc", "script", "voiceover"):
            self.assertTrue(p["stages"][stage]["primary"], stage)
        catalog = lib.catalog()
        for s in p["stages"].values():
            for n in [s["primary"]] + s["supporting"] + s["fallback"]:
                if n:
                    self.assertEqual(lib.status(n, catalog[n], ENV)[0], "AVAILABLE", n)
        self.assertLess(p["selected_count"], 30)
        return p

    def test1_cartoon_science(self):
        self.check("A 30-second 2D cartoon science explainer", "cartoon-2d", 30)

    def test2_history(self):
        self.check("A 45 second faceless animated historical story", "animated-story", 45)

    def test3_3d(self):
        self.check("A 60-second 3D animated educational video", "3d", 60)

    def test4_typography(self):
        self.check("A 20-second kinetic typography reel", "kinetic-typography", 20)

    def test5_cinematic(self):
        self.check("A 40s narrated cinematic motion graphics short", "motion-graphics", 40)

    def test6_blender_missing(self):
        p = self.check("A 30 second Blender animation of a rocket", "blender", 30)
        self.assertNotIn("blender", p["engine"])
        self.assertTrue(any("Blender" in w for w in p["warnings"]))

    def test7_no_cloud_key(self):
        p = self.check("A 30 second narrated video with cloud voice", "animated-explainer", 30)
        self.assertIn("local_fallback", p["stages"]["voiceover"])
        self.assertNotEqual(p["stages"]["voiceover"]["primary"], "text-to-speech")

    def test_missing_length_is_asked(self):
        self.assertTrue(route.plan("make a video about sleep", env=ENV)["questions"])


class Resume(unittest.TestCase):
    def test8_resume_and_stale(self):
        with tempfile.TemporaryDirectory() as t:
            d = subprocess.run([sys.executable, str(ROOT / "scripts/initialize_project.py"), "Why we dream",
                                "--seconds", "10", "--root", t], capture_output=True, text=True, check=True).stdout.strip()
            d = Path(d)
            for f, body in (("01-research/research.md", "a"), ("01-research/sources.json", "[]"), ("02-script/script.md", "v1")):
                (d / f).write_text(body)
            vp.mark(d, "research")
            vp.mark(d, "script")
            self.assertEqual(vp.inspect(d)["next"], "direction")
            (d / "01-research/research.md").write_text("changed")
            r = vp.inspect(d)
            self.assertEqual((r["stale"], r["next"]), (["script"], "script"))
            with self.assertRaises(SystemExit):
                vp.mark(d, "render")


if __name__ == "__main__":
    unittest.main()
