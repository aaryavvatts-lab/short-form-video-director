"""Runs under the Python that has faster_whisper. Prints recognised words as JSON. Never downloads."""
import json, subprocess, sys
import numpy
from faster_whisper import WhisperModel

audio = subprocess.run(["ffmpeg", "-v", "error", "-i", sys.argv[1], "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                       capture_output=True, check=True).stdout
names = ("small.en", "base.en") if sys.argv[2] == "english" else ("small", "base")
model = None
for name in names:  # best model already on this machine
    try:
        model = WhisperModel(name, device="cpu", compute_type="int8", local_files_only=True)
        break
    except Exception as error:
        problem = error
if model is None:
    sys.exit("no cached speech model: %s" % problem)
segments, _ = model.transcribe(numpy.frombuffer(audio, numpy.float32), word_timestamps=True)
print(json.dumps([{"word": w.word.strip(), "start": round(w.start, 3), "end": round(w.end, 3), "probability": round(w.probability, 3)}
                  for s in segments for w in s.words]))
