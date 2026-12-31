#!/usr/bin/env python3
"""Move the first word after each pause to where the sound really resumes.

Transcribers often place that word late. Usage: snap_words.py voiceover.wav word-timestamps.json
"""
import json, re, sys
import media


def resumes(audio):
    log = media.filtered(audio, "a", "silencedetect=noise=-40dB:d=0.2")
    return [float(x) for x in re.findall(r"silence_end: ([\d.]+)", log)]


def snap(words, onsets, reach=0.5):
    moved = []
    for onset in onsets:
        after = [i for i, w in enumerate(words) if w["start"] >= onset - reach]
        if not after:
            continue
        i = after[0]
        previous = words[i - 1]["end"] if i else 0.0
        if abs(words[i]["start"] - onset) <= reach and previous <= onset < words[i]["end"] and abs(words[i]["start"] - onset) > 0.04:
            moved.append((words[i]["word"], words[i]["start"], onset))
            words[i]["start"] = round(onset, 3)
    return moved


if __name__ == "__main__":
    audio, path = sys.argv[1], sys.argv[2]
    data = json.load(open(path))
    for word, old, new in snap(data["words"], resumes(audio)):
        print("%s %.2f -> %.2f" % (word, old, new))
    with open(path, "w") as f:
        json.dump(data, f, indent=1)
