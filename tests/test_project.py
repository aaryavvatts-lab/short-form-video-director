"""Integration tests: project state, artifact validators, recovery. Temporary folders, real media."""
import json, tempfile, unittest
from pathlib import Path
from helpers import HAVE_FFMPEG, clip, ffmpeg, put
import initialize_project, project
import validate_project as vp

SCRIPT = "Leaves turn yellow in autumn. The green fades and the color underneath finally shows through."
WORDS = SCRIPT.replace(".", "").split()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = initialize_project.create("Why leaves change color", 6, self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def done(self, stage):
        return project.set_stage(self.d, stage, "complete")

    def research(self, note="a"):
        put(self.d, "01-research/research.md", "Chlorophyll breaks down in autumn. " * 8 + note)
        put(self.d, "01-research/sources.json", [{"claim": "chlorophyll breaks down", "url": "https://example.org/leaves"}])

    def hooks(self):
        put(self.d, "02-script/hooks.json", {"chosen": 0, "candidates": [{"line": "a", "visual": "b", "clarity": 5, "originality": 4}] * 3})

    def through_script(self):
        self.research(); self.done("research")
        self.hooks(); self.done("hook")
        put(self.d, "02-script/script.md", "# Script\n" + SCRIPT); self.done("script")


class Init(Base):
    def test_unique_ids_and_folders(self):
        other = initialize_project.create("Why leaves change color", 6, self.tmp.name)
        self.assertNotEqual(self.d, other)
        self.assertEqual(project.summary(self.d)["next"], "research")
        self.assertTrue((self.d / "13-final").is_dir())

    def test_bad_length(self):
        with self.assertRaises(ValueError):
            initialize_project.create("x", 1000, self.tmp.name)


class Validation(Base):
    def rejected(self, stage):
        self.assertTrue(vp.check(self.d, stage, project.load(self.d)), stage)

    def test_every_stage_rejects_nothing_and_placeholders(self):
        for stage in vp.CHECKS:
            if stage != "request":
                self.rejected(stage)
        for stage in vp.REQUIRED:
            self.rejected(stage)

    def test_empty_and_placeholder_files(self):
        put(self.d, "01-research/research.md", "TODO " * 60)
        put(self.d, "01-research/sources.json", [])
        self.rejected("research")
        put(self.d, "05-storyboard/storyboard.json", {})
        self.rejected("storyboard")

    def test_malformed(self):
        put(self.d, "01-research/research.md", "x" * 300)
        put(self.d, "01-research/sources.json", "{not json")
        self.rejected("research")
        put(self.d, "02-script/hooks.json", [1, 2])
        self.rejected("hook")

    def test_script_length(self):
        put(self.d, "02-script/script.md", "word " * 80)
        self.rejected("script")

    def test_missing_asset_and_escape(self):
        put(self.d, "06-assets/asset-manifest.json", {"assets": [{"file": "06-assets/none.png", "origin": "own", "license": "own"}]})
        self.rejected("assets")
        put(self.tmp.name, "outside.txt", "x")
        put(self.d, "06-assets/asset-manifest.json", {"assets": [{"file": "../outside.txt", "origin": "own", "license": "own"}]})
        self.rejected("assets")

    def test_storyboard_gaps_and_overlaps(self):
        put(self.d, "02-script/script.md", SCRIPT)
        scene = lambda n, a, b: {"scene": n, "start": a, "end": b, "visual": "v", "animation": "a", "narration": SCRIPT}
        for bad in ([scene(1, 0, 2), scene(2, 3, 6)], [scene(1, 0, 4), scene(2, 3, 6)], [scene(1, 0, 5)]):
            put(self.d, "05-storyboard/storyboard.json", {"scenes": bad})
            self.rejected("storyboard")
        put(self.d, "05-storyboard/storyboard.json", {"scenes": [scene(1, 0, 3), scene(2, 3, 6)]})
        self.assertEqual(vp.check(self.d, "storyboard", project.load(self.d)), [])

    def test_captions(self):
        put(self.d, "02-script/script.md", SCRIPT)
        good = "1\n00:00:00,000 --> 00:00:02,000\nLeaves turn yellow in autumn.\n\n2\n00:00:02,000 --> 00:00:05,500\nThe green fades and the color underneath finally shows through.\n"
        for bad in ("hello", good.replace("00:00:02,000 --> 00:00:05", "00:00:01,000 --> 00:00:05"),
                    good.replace("05,500", "09,000"), good.split("\n\n")[0] + "\n"):
            put(self.d, "10-captions/captions.srt", bad)
            self.rejected("captions")
        put(self.d, "10-captions/captions.srt", good)
        self.assertEqual(vp.check(self.d, "captions", project.load(self.d)), [])

    def test_unrun_review_does_not_pass(self):
        put(self.d, "13-final/final.mp4", "bytes")
        checks = [{"name": n, "result": "pass", "evidence": "checked carefully"} for n in vp.REQUIRED["content_review"]]
        report = {"reviewed_sha256": project.digest(self.d / "13-final/final.mp4"), "checks": checks, "defects": []}
        name = "12-quality-control/content-review.json"
        put(self.d, name, report)
        self.assertEqual(vp.check(self.d, "content_review", project.load(self.d)), [])
        checks[0]["result"] = "not run"
        put(self.d, name, report)
        self.rejected("content_review")
        checks[0]["result"] = "pass"
        report["defects"] = [{"severity": "material", "note": "wrong fact", "resolved": False}]
        put(self.d, name, report)
        self.rejected("content_review")

    @unittest.skipUnless(HAVE_FFMPEG, "ffmpeg not installed")
    def test_voiceover_and_silence(self):
        put(self.d, "02-script/script.md", SCRIPT)
        step = 5.4 / len(WORDS)
        put(self.d, "04-voiceover/word-timestamps.json", {"source": "estimated", "words": [
            {"word": w, "start": i * step, "end": (i + 1) * step} for i, w in enumerate(WORDS)]})
        wav = self.d / "04-voiceover/voiceover.wav"
        ffmpeg("-f", "lavfi", "-i", "anullsrc=r=48000:d=5.5", "-t", "5.5", wav)
        self.rejected("voiceover")
        ffmpeg("-f", "lavfi", "-i", "sine=duration=5.5", wav)
        self.assertEqual(vp.check(self.d, "voiceover", project.load(self.d)), [])

    @unittest.skipUnless(HAVE_FFMPEG, "ffmpeg not installed")
    def test_animation_must_match_storyboard_and_decode(self):
        put(self.d, "05-storyboard/storyboard.json", {"scenes": [{"scene": 1, "start": 0, "end": 6}]})
        put(self.d, "07-animation/comp/index.html", "<div></div>")
        put(self.d, "07-animation/master.mp4", "not a video")
        plan = {"composition": "07-animation/comp/index.html", "scenes": [{"scene": 1, "file": "07-animation/master.mp4", "start": 0, "end": 6}]}
        put(self.d, "07-animation/animation-timeline.json", plan)
        self.rejected("animation")
        clip(self.d / "07-animation/master.mp4", 6, size="180x320", audio=False)
        self.assertEqual(vp.check(self.d, "animation", project.load(self.d)), [])


class Recovery(Base):
    def test_order_is_enforced(self):
        with self.assertRaises(project.StateError):
            project.set_stage(self.d, "render", "start")

    def test_interrupted_project_resumes(self):
        self.through_script()
        project.set_stage(self.d, "direction", "start")
        s = project.summary(self.d)
        self.assertEqual(s["ready"], ["direction", "voiceover"])
        self.assertIn("script", s["by_status"]["completed"])

    def test_upstream_change_invalidates_downstream_only(self):
        self.through_script()
        self.research("changed")
        s = project.summary(self.d)
        self.assertEqual(s["by_status"]["stale"], ["research", "hook", "script"])
        self.assertIn("request", s["by_status"]["completed"])
        self.done("research")  # hook files unchanged, but built on old research
        self.assertEqual(project.summary(self.d)["by_status"]["stale"], ["hook", "script"])

    def test_deleted_output_is_not_trusted(self):
        self.through_script()
        (self.d / "02-script/hooks.json").unlink()
        self.assertEqual(project.summary(self.d)["by_status"]["stale"], ["hook", "script"])

    def test_retries_then_blocked(self):
        for _ in range(3):
            with self.assertRaises(project.StateError):
                self.done("research")
        self.assertEqual(project.load(self.d)["stages"]["research"]["status"], "blocked")
        self.assertIsNone(project.summary(self.d)["next"])

    def test_skip_rules(self):
        with self.assertRaises(project.StateError):
            project.set_stage(self.d, "research", "skip", "no time")

    def test_scene_resume(self):
        put(self.d, "07-animation/a.html", "v1")
        put(self.d, "07-animation/a.mp4", "render")
        sha = project.digest(self.d / "07-animation/a.html")
        put(self.d, "07-animation/animation-timeline.json", {"scenes": [
            {"scene": 1, "file": "07-animation/a.mp4", "source": "07-animation/a.html", "source_sha256": sha},
            {"scene": 2, "file": "07-animation/b.mp4"}]})
        self.assertEqual(project.scenes_to_render(self.d), [2])
        put(self.d, "07-animation/a.html", "v2")
        self.assertEqual(project.scenes_to_render(self.d), [1, 2])

    def test_no_temp_files_left(self):
        self.assertEqual([p for p in Path(self.d).iterdir() if p.name.startswith(".tmp-")], [])


class WordTiming(unittest.TestCase):
    def test_late_word_snaps_to_the_pause_end(self):
        import snap_words
        words = [{"word": "a", "start": 0.0, "end": 1.9}, {"word": "b", "start": 2.62, "end": 2.7}]
        snap_words.snap(words, [2.31])
        self.assertEqual(words[1]["start"], 2.31)
        self.assertEqual(words[0]["start"], 0.0)


class Regressions(Base):
    """Each of these once got through."""

    def assets_done(self):
        put(self.d, "06-assets/a.txt", "art")
        put(self.d, "06-assets/asset-manifest.json", {"assets": [{"file": "06-assets/a.txt", "origin": "own", "license": "own"}]})
        return project.current_hashes(self.d, "assets", project.load(self.d))

    def test_referenced_files_are_tracked(self):
        before = self.assets_done()
        self.assertIn("06-assets/a.txt", before)
        (self.d / "06-assets/a.txt").unlink()
        self.assertNotEqual(project.current_hashes(self.d, "assets", project.load(self.d)), before)

    @unittest.skipUnless(HAVE_FFMPEG, "ffmpeg not installed")
    def test_short_shared_render_is_refused(self):
        put(self.d, "05-storyboard/storyboard.json", {"scenes": [{"scene": 1, "start": 0, "end": 3}, {"scene": 2, "start": 3, "end": 6}]})
        put(self.d, "07-animation/c.html", "x")
        clip(self.d / "07-animation/m.mp4", 3, size="180x320", audio=False)
        put(self.d, "07-animation/animation-timeline.json", {"composition": "07-animation/c.html", "scenes": [
            {"scene": n + 1, "file": "07-animation/m.mp4", "start": n * 3, "end": n * 3 + 3} for n in range(2)]})
        self.assertTrue(vp.check(self.d, "animation", project.load(self.d)))

    def test_unknown_severity_blocks(self):
        put(self.d, "13-final/final.mp4", "bytes")
        for severity in ("Material", "critical"):
            put(self.d, "12-quality-control/content-review.json", {
                "reviewed_sha256": project.digest(self.d / "13-final/final.mp4"),
                "checks": [{"name": n, "result": "pass", "evidence": "checked carefully"} for n in vp.REQUIRED["content_review"]],
                "defects": [{"severity": severity, "resolved": False}]})
            self.assertTrue(vp.check(self.d, "content_review", project.load(self.d)))

    def test_success_resets_retries(self):
        for _ in range(2):
            with self.assertRaises(project.StateError):
                self.done("research")
        self.research(); self.done("research")
        self.assertEqual(project.load(self.d)["stages"]["research"]["attempts"], 0)

    def test_still_picture_needs_a_reason(self):
        with self.assertRaises(project.StateError):
            project.allow_freeze(self.d, "")
        project.allow_freeze(self.d, "held end card")
        self.assertTrue(project.load(self.d)["allow_freeze"])
