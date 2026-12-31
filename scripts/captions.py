#!/usr/bin/env python3
"""Build captions from measured word times, and the styled overlay that gets burned at render.

  captions.py <project>     writes 10-captions/captions.srt from 04-voiceover/word-timestamps.json
"""
import json, re, sys
from pathlib import Path


def group(words, most=4, pause=0.3):
    out, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        if not nxt or len(cur) >= most or re.search(r"[.!?,:;]$", w["word"]) or nxt["start"] - w["end"] > pause:
            out.append(cur)
            cur = []
    return out


def respell(words, script):
    """Show the script's spelling and punctuation on the measured times, when the two line up word for word."""
    tokens = script.split()
    bare = lambda s: re.sub(r"\W", "", s.lower())
    if len(tokens) != len(words) or sum(bare(a) == bare(w["word"]) for a, w in zip(tokens, words)) < 0.8 * len(tokens):
        return words
    return [dict(w, word=a) for a, w in zip(tokens, words)]


def cues(words, total):
    groups = group(words)
    i = 0
    while i < len(groups):  # a cue too short to read joins its neighbour
        later = groups[i + 1][0]["start"] if i + 1 < len(groups) else total
        if len(groups) > 1 and later - groups[i][0]["start"] < 0.3:
            j = i if i + 1 < len(groups) else i - 1
            groups[j:j + 2] = [groups[j] + groups[j + 1]]
            i = max(j - 1, 0)
        else:
            i += 1
    out = []
    for k, g in enumerate(groups):
        later = groups[k + 1][0]["start"] if k + 1 < len(groups) else total
        end = min(max(g[-1]["end"] + 0.25, g[0]["start"] + 0.3), later, total)
        out.append({"start": g[0]["start"], "end": round(end, 3), "words": g,
                    "text": " ".join(w["word"] for w in g)})
    return out


def stamp(t):
    ms = int(round(t * 1000))
    return "%02d:%02d:%02d,%03d" % (ms // 3600000, ms // 60000 % 60, ms // 1000 % 60, ms % 1000)


def srt(items):
    return "\n".join("%d\n%s --> %s\n%s\n" % (i + 1, stamp(c["start"]), stamp(c["end"]), c["text"]) for i, c in enumerate(items))


def ass(items, width, height, scale=1.0):
    """Burned caption overlay sized for the output, lower middle, current word highlighted."""
    size = int(round(78 * width / 1080 * scale))
    when = lambda t: "%d:%02d:%05.2f" % (t // 3600, t % 3600 // 60, t % 60)
    clean = lambda s: s.replace("\\", "").replace("{", "(").replace("}", ")").replace("\n", " ")
    lines = ["[Script Info]", "ScriptType: v4.00+", "PlayResX: %d" % width, "PlayResY: %d" % height, "WrapStyle: 0",
             "[V4+ Styles]", "Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
             "Style: c,Arial,%d,&H00E3F1F7,&H00170C07,&H80000000,-1,1,%d,0,2,%d,%d,%d,1" % (size, max(2, size // 14), width // 11, width // 11, int(height * 0.22)),
             "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    for c in items:
        ws = c.get("words") or []
        spans = [(w["start"], ws[i + 1]["start"] if i + 1 < len(ws) else c["end"]) for i, w in enumerate(ws)] or [(c["start"], c["end"])]
        for i, (a, b) in enumerate(spans):
            text = " ".join(("{\\c&H0042C5F4&}%s{\\c&H00E3F1F7&}" if j == i else "%s") % clean(w["word"]) for j, w in enumerate(ws)) or clean(c["text"])
            if b > a:
                lines.append("Dialogue: 0,%s,%s,c,,0,0,0,,%s" % (when(a), when(b), text))
    return "\n".join(lines) + "\n"


def main():
    import project, validate_project
    folder = Path(sys.argv[1])
    state = project.load(folder)
    words = json.loads((folder / "04-voiceover/word-timestamps.json").read_text())["words"]
    script = folder / "02-script/script.md"
    if script.exists():
        words = respell(words, validate_project.spoken(folder))
    (folder / "10-captions/captions.srt").write_text(srt(cues(words, state["duration_s"])))
    print(folder / "10-captions/captions.srt")


if __name__ == "__main__":
    main()
