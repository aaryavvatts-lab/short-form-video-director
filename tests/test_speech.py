"""The real recogniser against real and fake speech. Needs faster-whisper with a cached model and macOS `say`."""
import shutil, subprocess, tempfile, unittest
from pathlib import Path
from helpers import HAVE_FFMPEG, SCRIPT, ffmpeg
import lib, speech

READY = HAVE_FFMPEG and shutil.which("say") and lib.transcriber()


@unittest.skipUnless(READY, "needs a local speech recogniser and the macOS say command")
class Speech(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.d = Path(cls.tmp.name)
        for name, text in (("good", SCRIPT), ("other", "Please remember to buy milk and bread from the corner shop today.")):
            subprocess.run(["say", "-o", str(cls.d / (name + ".aiff")), text], check=True)
            ffmpeg("-i", cls.d / (name + ".aiff"), "-ar", "48000", cls.d / (name + ".wav"))
        ffmpeg("-f", "lavfi", "-i", "sine=duration=5", cls.d / "tone.wav")
        cls.timed = speech.transcribe(cls.d / "good.wav")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_real_narration_passes(self):
        self.assertEqual(speech.verify(self.d / "good.wav", SCRIPT, self.timed), [])

    def test_sine_wave_and_unrelated_speech_fail(self):
        self.assertTrue(speech.verify(self.d / "tone.wav", SCRIPT, self.timed))
        self.assertTrue(speech.verify(self.d / "other.wav", SCRIPT, self.timed))
