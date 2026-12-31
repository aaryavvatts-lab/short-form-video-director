"""Integration tests: a whole project of real media through every stage, then attempts to cheat it.

The speech recogniser is replaced here; test_speech.py exercises the real one where it is installed.
"""
import json, tempfile, unittest
from pathlib import Path
from helpers import ENV, HAVE_FFMPEG, SCRIPT, Recogniser, build, clip, ffmpeg, produce, put, review, timing, voice
import captions, initialize_project, project, speech, validate_project as vp


@unittest.skipUnless(HAVE_FFMPEG, "ffmpeg not installed")
class Base(unittest.TestCase):
    extra = ""

    @classmethod
    def setUpClass(cls):
        cls.real = speech.transcribe
        speech.transcribe = Recogniser(timing())

    @classmethod
    def tearDownClass(cls):
        speech.transcribe = cls.real

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = build(self.tmp.name, self.extra)

    def tearDown(self):
        self.tmp.cleanup()

    def stale(self):
        return project.summary(self.d)["by_status"].get("stale", [])

    def problems(self, stage):
        return vp.check(self.d, stage, project.load(self.d))


class Narrated(Base):
    def test_complete_run_then_revisions(self):
        produce(self.d)
        self.assertTrue(project.summary(self.d)["finished"])
        # captions-only revision keeps the animation
        project.change(self.d, ["caption_scale=1.3"])
        self.assertEqual(self.stale()[0], "render")
        self.assertEqual(project.load(self.d)["stages"]["animation"]["status"], "completed")
        produce(self.d)
        # a script change reaches everything built on the script
        put(self.d, "02-script/script.md", "# Script\n" + SCRIPT + " Gold.")
        for stage in ("script", "voiceover", "animation", "render", "content_review", "delivery"):
            self.assertIn(stage, self.stale(), stage)
        self.assertEqual(project.load(self.d)["stages"]["research"]["status"], "completed")

    def test_each_setting_invalidates_what_depends_on_it(self):
        produce(self.d)
        for assignment, first, keeps in [("resolution=1440p", "animation", "voiceover"), ("captions=srt", "captions", "animation"),
                                         ("topic=Something else", "research", None), ("duration_s=7", "script", "research")]:
            before = (self.d / "project.json").read_text()
            project.change(self.d, [assignment])
            self.assertEqual(self.stale()[0], first, assignment)
            if keeps:
                self.assertEqual(project.load(self.d)["stages"][keeps]["status"], "completed", assignment)
            (self.d / "project.json").write_text(before)

    def test_editing_project_json_by_hand_is_noticed(self):
        produce(self.d, "research")
        state = project.load(self.d)
        state["topic"] = "Another topic"
        project.write_json(self.d / "project.json", state)
        self.assertEqual(self.stale(), ["research"])

    def test_wrong_words_are_refused(self):
        produce(self.d, "direction")
        speech.transcribe = Recogniser([dict(w, word="banana") for w in timing()])
        try:
            self.assertTrue(self.problems("voiceover"))
        finally:
            speech.transcribe = Recogniser(timing())

    def test_late_claimed_times_are_refused(self):
        put(self.d, "04-voiceover/word-timestamps.json", {"source": "measured", "words": [
            dict(w, start=w["start"] + 0.6, end=w["end"] + 0.6) for w in timing(4.6)]})
        self.assertTrue(self.problems("voiceover"))

    def test_no_recogniser_means_not_verified(self):
        def missing(path, language="english"):
            raise speech.SpeechError("narration cannot be verified")
        speech.transcribe = missing
        try:
            self.assertIn("cannot be verified", self.problems("voiceover")[0])
        finally:
            speech.transcribe = Recogniser(timing())

    def test_unrelated_edit_is_refused(self):
        produce(self.d, "animation")
        clip(self.d / "08-editing/edit.mp4", 6, audio=False, source="rgbtestsrc")
        self.assertTrue(self.problems("editing"))

    def test_incomplete_edit_list_is_refused(self):
        produce(self.d, "animation")
        put(self.d, "08-editing/edit-decision-list.json", {"output": "08-editing/edit.mp4", "clips": [{"file": "07-animation/master.mp4", "in": 0, "out": 3}]})
        self.assertTrue(self.problems("editing"))

    def test_mix_without_narration_is_refused(self):
        produce(self.d, "editing")
        voice(self.d / "09-sound-design/mix.wav", 6, pitch=700)
        ffmpeg("-f", "lavfi", "-i", "sine=frequency=700:duration=6", "-ar", "48000", self.d / "09-sound-design/mix.wav")
        self.assertTrue(self.problems("sound"))

    def test_wrong_captions_are_refused(self):
        produce(self.d, "voiceover")
        cues = captions.cues(timing(), 6)
        for bad in (captions.srt([dict(c, text="something else") for c in cues]),
                    captions.srt([dict(c, start=c["start"] + 0.5, end=c["end"] + 0.5) for c in cues[:-1]]),
                    captions.srt(cues[:2])):
            put(self.d, "10-captions/captions.srt", bad)
            self.assertTrue(self.problems("captions"))

    def test_final_from_another_video_or_without_captions_is_refused(self):
        produce(self.d, "render")
        final = self.d / "13-final/final.mp4"
        ffmpeg("-i", self.d / "08-editing/edit.mp4", "-i", self.d / "09-sound-design/mix.wav", "-c:v", "copy", "-c:a", "aac",
               "-ar", "48000", "-movflags", "+faststart", "-t", "6", final)
        self.assertTrue(self.problems("render"))  # no burned captions

    def test_generic_review_is_refused(self):
        import qc
        produce(self.d, "render")
        qc.evidence(self.d)
        stage = "visual_review"
        put(self.d, "12-quality-control/visual-review.json", {"reviewed_sha256": project.digest(self.d / "13-final/final.mp4"), "checks": [
            {"name": n, "result": "pass", "evidence": "checked carefully"} for n in vp.REQUIRED[stage]]})
        self.assertTrue(self.problems(stage))
        review(self.d, stage)
        self.assertEqual(self.problems(stage), [])
        for bad in (dict(result="unverified"), dict(result="pass", defects=[{"severity": "Material", "resolved": False}])):
            review(self.d, stage, **bad)
            self.assertTrue(self.problems(stage))

    def test_changed_composition_dependency_and_scene_cache(self):
        produce(self.d, "animation")
        for n in (1, 2):
            project.scene_done(self.d, n)
        self.assertEqual(project.scenes_to_render(self.d), [])
        put(self.d, "07-animation/composition/style.css", "div{color:blue}")
        self.assertEqual(project.scenes_to_render(self.d), [1, 2])
        self.assertIn("animation", self.stale())

    def test_settings_change_invalidates_scene_cache(self):
        produce(self.d, "animation")
        project.scene_done(self.d, 1)
        project.change(self.d, ["fps=60"])
        self.assertIn(1, project.scenes_to_render(self.d))

    def test_interrupted_animation_resumes(self):
        produce(self.d, "assets")
        project.set_stage(self.d, "animation", "start")
        project.scene_done(self.d, 1)
        self.assertEqual(project.scenes_to_render(self.d), [2])
        self.assertEqual(project.summary(self.d)["next"], "animation")

    def test_symlink_and_path_escape(self):
        outside = put(self.tmp.name, "outside.txt", "secret")
        (self.d / "06-assets/link.txt").symlink_to(outside)
        for name in ("06-assets/link.txt", "../outside.txt", str(outside)):
            put(self.d, "06-assets/asset-manifest.json", {"assets": [{"file": name, "origin": "x", "license": "x"}]})
            self.assertTrue(self.problems("assets"), name)

    def test_strict_json(self):
        put(self.d, "05-storyboard/storyboard.json", '{"scenes":[{"scene":1,"start":0,"end":NaN}]}')
        self.assertTrue(self.problems("storyboard"))
        for body in ('[]', '{"candidates":"x","chosen":true}'):
            put(self.d, "02-script/hooks.json", body)
            self.assertTrue(self.problems("hook"), body)

    def test_retries_then_block_and_revision(self):
        put(self.d, "01-research/sources.json", "[]")
        for _ in range(3):
            with self.assertRaises(project.StateError):
                project.set_stage(self.d, "research", "complete")
        self.assertEqual(project.load(self.d)["stages"]["research"]["status"], "blocked")
        project.set_stage(self.d, "research", "reset")
        with self.assertRaises(project.StateError):
            project.set_stage(self.d, "research", "redo")


class MusicOnly(Base):
    extra = "without narration"

    def test_full_run_without_speech_or_captions(self):
        self.assertEqual(project.load(self.d)["stages"]["captions"]["status"], "skipped")
        produce(self.d)
        self.assertTrue(project.summary(self.d)["finished"])


class Silent(Base):
    extra = ", completely silent"

    def test_full_run_with_no_audio_stream(self):
        produce(self.d)
        import media
        self.assertNotIn("audio", media.probe(self.d / "13-final/final.mp4")[0])
        self.assertEqual(project.load(self.d)["stages"]["sound"]["status"], "skipped")


class Modes(Base):
    def test_narrated_video_cannot_drop_its_sound(self):
        with self.assertRaises(project.StateError):
            project.set_stage(self.d, "sound", "skip", "no time")
        self.assertNotIn("sound", project.summary(self.d)["by_status"].get("skipped", []))

    def test_blocked_engine_is_recorded(self):
        d = initialize_project.create("30 second cinematic 3D animation about stars", root=self.tmp.name, env=ENV)
        self.assertEqual(project.load(d)["stages"]["animation"]["status"], "blocked")

    def test_conflicts_stop_initialization(self):
        with self.assertRaises(ValueError):
            initialize_project.create("30s 2D cartoon 3D animation about rain", root=self.tmp.name, env=ENV)


class WordTiming(unittest.TestCase):
    def test_late_word_snaps_to_the_pause_end(self):
        import snap_words
        words = [{"word": "a", "start": 0.0, "end": 1.9}, {"word": "b", "start": 2.62, "end": 2.7}]
        snap_words.snap(words, [2.31])
        self.assertEqual([w["start"] for w in words], [0.0, 2.31])
