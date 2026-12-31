"""Each test reproduces a way the first version of this release could be fooled or was wrong."""
import shutil, unittest
from pathlib import Path
from helpers import ENV, Recogniser, build, clip, ffmpeg, produce, put, timing
from test_project import Base
import captions, project, request, speech, textnorm, validate_project as vp


class Stale(Base):
    def test_new_topic_cannot_be_completed_with_old_files(self):
        produce(self.d)
        project.change(self.d, ["topic=How submarines dive"])
        with self.assertRaises(project.StateError):
            project.set_stage(self.d, "research", "complete")
        project.set_stage(self.d, "research", "keep", "same sources cover it")
        self.assertEqual(project.set_stage(self.d, "research", "complete"), "completed")

    def test_old_export_is_not_accepted_for_new_settings(self):
        produce(self.d)
        project.change(self.d, ["caption_scale=1.8"])
        with self.assertRaises(project.StateError):
            project.set_stage(self.d, "render", "complete")

    def test_delivered_files_are_watched(self):
        produce(self.d)
        for name in ("13-final/captions.srt", "13-final/export-info.json"):
            before = (self.d / name).read_text()
            (self.d / name).write_text("{}")
            self.assertTrue(project.summary(self.d)["by_status"].get("stale"), name)
            (self.d / name).write_text(before)
            produce(self.d)

    def test_imported_sources_are_followed(self):
        put(self.d, "07-animation/composition/main.js", 'import {c} from "./theme"')
        put(self.d, "07-animation/composition/theme.js", "export const c=1")
        put(self.d, "07-animation/composition/index.html", '<script src="main.js"></script>')
        self.assertIn("07-animation/composition/theme.js", project.dependencies(self.d, "07-animation/composition/index.html"))


class Edits(Base):
    def test_repeated_or_reordered_clips_are_refused(self):
        produce(self.d, "animation")
        for clips in ([(0, 1)] * 6, [(3, 6), (0, 3)]):
            put(self.d, "08-editing/edit-decision-list.json", {"output": "08-editing/edit.mp4", "clips": [
                {"file": "07-animation/master.mp4", "in": a, "out": b} for a, b in clips]})
            self.assertTrue(vp.check(self.d, "editing", project.load(self.d)), clips)

    def test_two_files_of_two_scenes_each(self):
        import media
        a, b = bytearray([10] * 14400), bytearray([10] * 14400)
        b[2000:2400] = bytes([240] * 400)  # a different word on the same title card
        self.assertFalse(media.same_picture(bytes(a), bytes(b)))


class Words(unittest.TestCase):
    def test_numbers_match_however_written(self):
        for a, b in [("$5", "five dollars"), ("100", "one hundred"), ("2026", "twenty twenty six"),
                     ("1,000,000", "a million"), ("21st", "twenty-first"), ("5%", "five percent"),
                     ("1969", "nineteen sixty nine"), ("isn't", "is not")]:
            self.assertEqual(textnorm.words(a), textnorm.words(b), a)

    def test_meaning_changes_are_refused(self):
        script = textnorm.words("This mushroom is not safe to eat. It grows in three days.")
        said = textnorm.words("This mushroom is now safe to eat. It grows in thirty days.")
        self.assertTrue(textnorm.critical(script, said))

    def test_other_writing_systems(self):
        self.assertEqual(textnorm.words("पत्ते पीले हैं"), ["पत्ते", "पीले", "हैं"])
        self.assertGreater(len(textnorm.words("葉は秋に黄色になる。")), 6)

    def test_spanish_todo_is_not_a_placeholder(self):
        self.assertFalse(vp.PLACEHOLDER.search("Todo el verde desaparece."))
        self.assertTrue(vp.PLACEHOLDER.search("TODO write this"))


class Captions(unittest.TestCase):
    def test_no_cue_is_too_short(self):
        words = [{"word": "No.", "start": 0.0, "end": 0.15}, {"word": "Never.", "start": 0.18, "end": 0.6}]
        self.assertTrue(all(c["end"] - c["start"] >= 0.25 for c in captions.cues(words, 6)))

    def test_punctuation_token_loses_no_word(self):
        cue = [{"start": 0.0, "end": 3.0, "text": "Leaves — turn yellow"}]
        got = vp.attach_words(cue, [{"word": w, "start": i, "end": i + 0.5} for i, w in enumerate(["Leaves", "turn", "yellow"])])
        self.assertEqual(got[0]["words"], [])  # shown whole, so nothing is dropped


class Phrasing(unittest.TestCase):
    def read(self, text):
        return request.interpret(text)

    def test_the_subject_cannot_change_the_sound(self):
        for text in ("a 30 second video on the no sound zone in space", "a 30 second video about a day in the life of a silent reel projector"):
            self.assertEqual(self.read(text)["audio_mode"], "narrated", text)

    def test_sound_and_caption_wishes(self):
        for tail, audio, caps in [(". Silent.", "silent", "none"), (" with no audio, please", "silent", "none"),
                                  (" without any narration", "music", "none"), (", don't add narration", "music", "none"),
                                  (", don't burn the captions", "narrated", "srt"), (", captions as a separate srt file", "narrated", "srt"),
                                  (", without burned-in captions", "narrated", "srt")]:
            r = self.read("a 30 second video about cats" + tail)
            self.assertEqual((r["audio_mode"], r["captions"], r["topic"]), (audio, caps, "cats"), tail)

    def test_rate_length_and_language(self):
        r = self.read("60 second video about rain, 4K 60fps")
        self.assertEqual((r["fps"], r["width"], r["topic"]), (60, 2160, "rain"))
        self.assertEqual(self.read("30 second video about cats, in Spanish please")["language"], "spanish")
        self.assertEqual(self.read("Spanish 30 second video about cats")["language"], "spanish")
        self.assertEqual(self.read("a 1 min 30 video about cats")["seconds"], 90)
        self.assertEqual(self.read("A half-minute short about cats")["seconds"], 30)
        self.assertEqual(self.read("Topic: cats\nDuration: 30")["seconds"], 30)
        self.assertEqual(self.read("a video about the 4 minute mile, 30 seconds long")["seconds"], 30)


class SecondPass(Base):
    def test_redo_twice_still_needs_new_files(self):
        produce(self.d)
        for _ in range(2):
            project.set_stage(self.d, "research", "redo", "again")
        with self.assertRaises(project.StateError):
            project.set_stage(self.d, "research", "complete")

    def test_new_setting_keys_do_not_reopen_old_work(self):
        produce(self.d, "research")
        state = project.load(self.d)
        del state["stages"]["research"]["config"]["language"]
        project.write_json(self.d / "project.json", state)
        self.assertEqual(project.summary(self.d)["by_status"].get("stale"), None)

    def test_reused_render_and_head_handle(self):
        scene = {"start": 6, "end": 9, "offset": 0}
        self.assertEqual(vp.file_offset(scene, 0), 0)
        self.assertEqual(vp.file_offset({"start": 6, "end": 9}, 0), 6)

    def test_declared_head_handle_is_accepted(self):
        clip(self.d / "07-animation/master.mp4", 6.5, audio=False)
        ffmpeg("-ss", "0.5", "-i", self.d / "07-animation/master.mp4", "-t", "6", "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", self.d / "08-editing/edit.mp4")
        import json
        plan = json.loads((self.d / "07-animation/animation-timeline.json").read_text())
        for scene in plan["scenes"]:
            scene["offset"] = scene["start"] + 0.5
        put(self.d, "07-animation/animation-timeline.json", plan)
        put(self.d, "08-editing/edit-decision-list.json", {"output": "08-editing/edit.mp4", "clips": [{"file": "07-animation/master.mp4", "in": 0.5, "out": 6.5}]})
        produce(self.d, "editing")

    def test_large_captions_still_export(self):
        project.change(self.d, ["caption_scale=1.8"])
        produce(self.d, "render")


class SecondPassWords(unittest.TestCase):
    def test_spoken_numbers_in_other_shapes(self):
        for script, heard in [("ten, twenty, thirty", "10, 20, 30"), ("two thousand and five", "2005"), ("the nineteen nineties", "the 1990s"),
                              ("one point five", "1.5"), ("ten thirty", "10:30"), ("nineteen oh five", "1905"),
                              ("one and a half million", "1.5 million")]:
            self.assertEqual(textnorm.critical(textnorm.words(script), textnorm.words(heard)), "", script)
        self.assertEqual(textnorm.critical(textnorm.words("Son cinco"), textnorm.words("Son 5"), "spanish"), "")
        self.assertTrue(textnorm.critical(textnorm.words("in three days"), textnorm.words("in thirty days")))

    def test_subject_words_stay_in_the_subject(self):
        for text in ("30 second video: the French Revolution", "History of Japanese tea, 30 seconds",
                     "Make a 30 second Italian cooking video about pasta"):
            self.assertEqual(request.interpret(text)["language"], "english", text)
        for subject in ("running, a mile in under 4 minutes", "sleep, and why you wake up after 90 minutes",
                        "manners, why we say please", "how to grow a following on youtube",
                        "the night the radio went completely silent"):
            r = request.interpret("a 30 second video about " + subject)
            self.assertEqual((r["topic"], r["audio_mode"], r["conflicts"]), (subject, "narrated", []), subject)
