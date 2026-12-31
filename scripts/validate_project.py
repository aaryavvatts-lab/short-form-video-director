#!/usr/bin/env python3
"""Artifact checks per stage. A file that merely exists is never enough.

  validate_project.py <dir> [--stage STAGE]   report problems without changing state
"""
import argparse, json, re, sys
from pathlib import Path
import media, validate_export
from stages import STAGES

PLACEHOLDER = re.compile(r"\b(todo|tbd|lorem ipsum|placeholder)\b|<[^>]{0,40}here>", re.I)


class Bad(ValueError):
    pass


def need(condition, message):
    if not condition:
        raise Bad(message)


def inside(folder, name):
    need(isinstance(name, str) and name, "a file path is empty")
    p = (folder / name).resolve()
    need(folder.resolve() in p.parents, "%s is outside the project" % name)
    need(p.is_file() and p.stat().st_size > 0, "%s is missing or empty" % name)
    return p


def text(folder, name, minimum=1):
    t = inside(folder, name).read_text(errors="replace").strip()
    need(len(t) >= minimum, "%s is too short" % name)
    need(not PLACEHOLDER.search(t), "%s still has placeholder text" % name)
    return t


def data(folder, name):
    try:
        return json.loads(inside(folder, name).read_text())
    except ValueError as e:
        raise Bad("%s is not valid JSON: %s" % (name, e))


def number(x):
    need(isinstance(x, (int, float)) and not isinstance(x, bool), "expected a number, got %r" % (x,))
    return float(x)


def words(s):
    return re.findall(r"[a-z0-9']+", s.lower())


def coverage(expected, actual):
    """Share of the expected words that appear, in order."""
    from difflib import SequenceMatcher
    if not expected:
        return 1.0
    blocks = SequenceMatcher(None, expected, actual, autojunk=False).get_matching_blocks()
    return sum(b.size for b in blocks) / len(expected)


def spoken(folder):
    """Narration from script.md: everything except headings, comments and [bracketed] directions."""
    lines = [l for l in text(folder, "02-script/script.md").splitlines() if not l.startswith(("#", "<!--", ">"))]
    return re.sub(r"\[[^\]]*\]", " ", " ".join(lines))


def timed(items, total, label, key_start="start", key_end="end", contiguous=False, gap=0.05):
    need(isinstance(items, list) and items, "%s is empty" % label)
    last = 0.0
    for i, item in enumerate(items):
        start, end = number(item.get(key_start)), number(item.get(key_end))
        need(end > start >= 0, "%s %d has an invalid time range" % (label, i + 1))
        need(start >= last - gap, "%s %d overlaps the one before" % (label, i + 1))
        if contiguous:
            need(abs(start - last) <= gap, "%s %d leaves a gap at %.2fs" % (label, i + 1, last))
        need(end <= total + gap, "%s %d runs past %.2fs" % (label, i + 1, total))
        last = end
    if contiguous:
        need(abs(last - total) <= 0.1, "%s ends at %.2fs, not %.2fs" % (label, last, total))


def audio_file(folder, name, low, high):
    p = inside(folder, name)
    media.decode(p)
    length = media.seconds(p)
    need(low <= length <= high, "%s is %.2fs, expected %.2f to %.2f" % (name, length, low, high))
    need(media.mean_volume(p) > -50, "%s is silent" % name)
    return length


def request(f, s, d):
    need(str(s.get("topic", "")).strip(), "no topic")
    need(5 <= number(s.get("duration_s")) <= 180, "duration must be 5 to 180 seconds")


def research(f, s, d):
    text(f, "01-research/research.md", 200)
    sources = data(f, "01-research/sources.json")
    need(isinstance(sources, list) and sources, "no sources recorded")
    for x in sources:
        need(str(x.get("claim", "")).strip() and re.match(r"https?://[^\s/]+\.[^\s]+", str(x.get("url", ""))),
             "every source needs a claim and a web address")


def hook(f, s, d):
    h = data(f, "02-script/hooks.json")
    c = h.get("candidates", [])
    need(len(c) >= 3, "write at least three hooks")
    for x in c:
        need(x.get("line") and x.get("visual"), "each hook needs a line and a first visual")
        need(1 <= number(x.get("clarity")) <= 5 and 1 <= number(x.get("originality")) <= 5, "score clarity and originality 1 to 5")
    need(isinstance(h.get("chosen"), int) and 0 <= h["chosen"] < len(c), "mark the chosen hook by index")


def script(f, s, d):
    n = len(words(spoken(f)))
    if s.get("narrated", True):
        need(d * 1.4 <= n <= d * 3.3, "%d spoken words does not fit %.0fs (about %d fit)" % (n, d, d * 2.5))
        need(len(re.findall(r"[.!?]", spoken(f))) >= 2, "a script needs at least two sentences")
    else:
        need(n >= 3, "write the on-screen text")


def direction(f, s, d):
    t = text(f, "03-creative-direction/creative-brief.md", 200)
    sections = {m[0].strip().lower(): m[1].strip() for m in re.findall(r"^#+\s*(.+)$\n((?:(?!^#).*\n?)*)", t, re.M)}
    for name in ("art direction", "palette", "type", "characters", "camera", "motion"):
        need(any(k.startswith(name) and v for k, v in sections.items()), "the brief needs a filled '%s' section" % name)


def voiceover(f, s, d):
    t = data(f, "04-voiceover/word-timestamps.json")
    source = t.get("source")
    if not s.get("narrated", True):
        need(source == "beats", "without narration, set source to 'beats' and list beats")
        timed(t.get("beats"), d, "beat", contiguous=True)
        return
    need(source in ("measured", "sentence", "estimated"), "say how the times were obtained: measured, sentence or estimated")
    length = audio_file(f, "04-voiceover/voiceover.wav", d * 0.8, d + 0.3)
    timed(t.get("words"), length, "word", gap=0.08)
    got = words(" ".join(str(w.get("word", "")) for w in t["words"]))
    share = coverage(words(spoken(f)), got)
    need(share >= 0.8, "timed words match only %d%% of the script" % (share * 100))


def storyboard(f, s, d):
    scenes = data(f, "05-storyboard/storyboard.json").get("scenes")
    timed(scenes, d, "scene", contiguous=True)
    for i, x in enumerate(scenes):
        need(x.get("scene") == i + 1, "number scenes 1, 2, 3 in order")
        need(str(x.get("visual", "")).strip() and str(x.get("animation", "")).strip(), "scene %d needs visual and animation" % (i + 1))
    if s.get("narrated", True):
        share = coverage(words(spoken(f)), words(" ".join(x.get("narration", "") for x in scenes)))
        need(share >= 0.9, "scenes cover only %d%% of the narration" % (share * 100))


def assets(f, s, d):
    items = data(f, "06-assets/asset-manifest.json").get("assets")
    need(isinstance(items, list) and items, "no assets listed")
    for x in items:
        inside(f, x.get("file"))
        need(str(x.get("origin", "")).strip() and str(x.get("license", "")).strip(), "%s needs origin and license" % x.get("file"))


def animation(f, s, d):
    plan = data(f, "07-animation/animation-timeline.json")
    inside(f, plan.get("composition"))
    scenes = plan.get("scenes")
    timed(scenes, d, "scene", contiguous=True)
    board = data(f, "05-storyboard/storyboard.json")["scenes"]
    need([x.get("scene") for x in scenes] == [x.get("scene") for x in board], "scenes differ from the storyboard")
    for a, b in zip(scenes, board):
        need(abs(a["start"] - b["start"]) <= 0.1 and abs(a["end"] - b["end"]) <= 0.1, "scene %s timing differs from the storyboard" % a["scene"])
    for name in sorted({x.get("file") for x in scenes}):
        p = inside(f, name)
        media.decode(p)
        streams, _ = media.probe(p)
        need("video" in streams, "%s has no picture" % name)
        used = [x for x in scenes if x.get("file") == name]
        length = media.seconds(p)
        # one file for several scenes is a shared timeline and must reach the last one
        enough = (length >= max(x["end"] for x in used) - 0.15 if len(used) > 1
                  else length >= used[0]["end"] - used[0]["start"] - 0.15)
        need(enough, "%s is shorter than its scenes" % name)


def editing(f, s, d):
    edl = data(f, "08-editing/edit-decision-list.json")
    clips = edl.get("clips")
    need(isinstance(clips, list) and clips, "no clips listed")
    for c in clips:
        length = media.seconds(inside(f, c.get("file")))
        need(0 <= number(c.get("in")) < number(c.get("out")) <= length + 0.1, "clip range does not fit %s" % c.get("file"))
    out = inside(f, edl.get("output"))
    media.decode(out)
    need(abs(media.seconds(out) - d) <= 0.5, "the edit is %.2fs, not %.2fs" % (media.seconds(out), d))


def parse_srt(t):
    cues = []
    stamp = r"(\d\d):([0-5]\d):([0-5]\d),(\d{3})"
    for block in re.split(r"\n\s*\n", t.replace("\r", "").strip()):
        lines = block.split("\n")
        need(len(lines) >= 3 and lines[0].strip().isdigit(), "bad caption block: %r" % block[:40])
        m = re.match(stamp + " --> " + stamp + r"\s*$", lines[1])
        need(m, "bad caption time: %r" % lines[1])
        g = [int(x) for x in m.groups()]
        cues.append({"start": g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000,
                     "end": g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000, "text": " ".join(lines[2:])})
    return cues


def captions(f, s, d):
    cues = parse_srt(text(f, "10-captions/captions.srt"))
    timed(cues, d, "caption", gap=0.001)
    if s.get("narrated", True):
        said = words(spoken(f))
        shown = words(" ".join(c["text"] for c in cues))
        share = min(coverage(said, shown), coverage(shown, said))
        need(share >= 0.9, "captions match only %d%% of the narration" % (share * 100))


def sound(f, s, d):
    cues = data(f, "09-sound-design/sound-cues.json").get("cues")
    need(isinstance(cues, list), "cues must be a list")
    for c in cues:
        need(0 <= number(c.get("time")) < d, "a cue is outside the video")
        media.decode(inside(f, c.get("file")))
        number(c.get("gain_db"))
    audio_file(f, "09-sound-design/mix.wav", d - 0.5, d + 0.5)


def render(f, s, d):
    failed = [n for n, ok, _ in validate_export.check(str(inside(f, "13-final/final.mp4")), d, s.get("fps", 30), s.get("allow_freeze", False)) if not ok]
    need(not failed, "export checks failed: " + ", ".join(failed))


REQUIRED = {"content_review": ["facts", "hook", "script", "story", "narration", "pacing", "payoff"],
            "visual_review": ["animation", "graphics", "consistency", "camera", "transitions", "type", "captions", "composition"],
            "technical_review": ["export validation", "audio sync", "caption sync"]}


def review(stage, f):
    from project import digest
    r = data(f, STAGES[stage][2][0])
    final = inside(f, "13-final/final.mp4")
    need(r.get("reviewed_sha256") == digest(final), "review is not of the current final.mp4")
    checks = {str(c.get("name", "")).lower(): c for c in r.get("checks", [])}
    for name in REQUIRED[stage]:
        need(name in checks, "missing check: " + name)
        need(checks[name].get("result") == "pass", "check '%s' is %s" % (name, checks[name].get("result", "not run")))
        need(len(str(checks[name].get("evidence", "")).strip()) >= 8, "check '%s' needs evidence" % name)
    for x in r.get("defects", []):
        need(x.get("severity") in ("material", "minor"), "defect severity must be 'material' or 'minor'")
        need(x.get("severity") != "material" or x.get("resolved") is True, "unresolved material defect: %s" % x.get("note"))


def corrections(f, s, d):
    from project import digest
    c = data(f, "12-quality-control/corrections.json")
    need(isinstance(c.get("corrections"), list), "list the corrections (empty if none were needed)")
    need(c.get("final_sha256") == digest(inside(f, "13-final/final.mp4")), "final_sha256 does not match final.mp4")


def delivery(f, s, d):
    t = text(f, "13-final/publish.md", 60)
    for word in ("youtube", "instagram", "tiktok", "#"):
        need(word in t.lower(), "publish.md is missing %s" % word)
    streams, _ = media.probe(inside(f, "13-final/cover.png"))
    need("video" in streams, "cover.png is not an image")
    if s["stages"]["captions"]["status"] != "skipped":
        parse_srt(text(f, "13-final/captions.srt"))


CHECKS = {"request": request, "research": research, "hook": hook, "script": script, "direction": direction,
          "voiceover": voiceover, "storyboard": storyboard, "assets": assets, "animation": animation,
          "editing": editing, "captions": captions, "sound": sound, "render": render,
          "corrections": corrections, "delivery": delivery}


def check(folder, stage, state):
    """List of problems; empty means the stage's artifacts are acceptable."""
    folder = Path(folder)
    try:
        if stage in REQUIRED:
            review(stage, folder)
        else:
            CHECKS[stage](folder, state, float(state.get("duration_s") or 0))
    except (Bad, media.MediaError) as e:
        return [str(e)]
    except (OSError, KeyError, TypeError, AttributeError, ValueError) as e:
        return ["malformed artifact: %s: %s" % (type(e).__name__, e)]
    return []


def main():
    import project
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("folder")
    a.add_argument("--stage", choices=list(STAGES))
    x = a.parse_args()
    state = project.load(x.folder)
    stages = [x.stage] if x.stage else [s for s, r in state["stages"].items() if r["status"] == "completed"]
    problems = {s: e for s in stages if (e := check(x.folder, s, state))}
    print(json.dumps({"checked": stages, "problems": problems}, indent=1))
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
