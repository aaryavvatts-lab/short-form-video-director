#!/usr/bin/env python3
"""Artifact checks per stage. A file that merely exists is never enough, and each stage must agree with the ones before it.

  validate_project.py <dir> [--stage STAGE]   report problems without changing state
"""
import argparse, json, math, re, sys
from pathlib import Path
import media, speech, textnorm, validate_export
from speech import coverage, words
from stages import STAGES

PLACEHOLDER = re.compile(r"\b(TODO|TBD)\b|(?i:\blorem ipsum\b|\bplaceholder\b|<[^>]{0,40}here>)")


class Bad(ValueError):
    pass


def need(condition, message):
    if not condition:
        raise Bad(message)


def inside(folder, name):
    need(isinstance(name, str) and name.strip(), "a file path is empty")
    p = (folder / name).resolve()
    need(folder.resolve() in p.parents, "%s is outside the project" % name)
    need(p.is_file() and p.stat().st_size > 0, "%s is missing or empty" % name)
    return p


def text(folder, name, minimum=1):
    t = inside(folder, name).read_text(errors="replace").strip()
    need(len(t) >= minimum, "%s is too short" % name)
    need(not PLACEHOLDER.search(t), "%s still has placeholder text" % name)
    return t


def data(folder, name, kind=dict):
    def reject(constant):
        raise ValueError("%s is not allowed" % constant)
    try:
        out = json.loads(inside(folder, name).read_text(), parse_constant=reject)
    except ValueError as e:
        raise Bad("%s is not valid JSON: %s" % (name, e))
    need(isinstance(out, kind), "%s must be a JSON %s" % (name, "object" if kind is dict else "list"))
    return out


def number(x):
    need(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x), "expected a number, got %r" % (x,))
    return float(x)


def string(x, what):
    need(isinstance(x, str) and x.strip(), "%s must be non-empty text" % what)
    return x.strip()


def entries(x, what):
    need(isinstance(x, list) and x and all(isinstance(i, dict) for i in x), "%s must be a non-empty list of objects" % what)
    return x


def spoken(folder):
    """Narration from script.md: everything except headings, comments and [bracketed] directions."""
    lines = [l for l in text(folder, "02-script/script.md").splitlines() if not l.startswith(("#", "<!--", ">"))]
    return re.sub(r"\[[^\]]*\]", " ", " ".join(lines))


def timed(items, total, label, contiguous=False, gap=0.05):
    entries(items, label)
    last = 0.0
    for i, item in enumerate(items):
        start, end = number(item.get("start")), number(item.get("end"))
        need(end > start >= 0, "%s %d has an invalid time range" % (label, i + 1))
        need(start >= last - gap, "%s %d overlaps the one before" % (label, i + 1))
        if contiguous:
            need(abs(start - last) <= gap, "%s %d leaves a gap at %.2fs" % (label, i + 1, last))
        need(end <= total + gap, "%s %d runs past %.2fs" % (label, i + 1, total))
        last = end
    if contiguous:
        need(abs(last - total) <= 0.1, "%s ends at %.2fs, not %.2fs" % (label, last, total))


def narrated(s):
    return s.get("audio_mode") == "narrated"


def request(f, s, d):
    string(s.get("topic"), "topic")
    need(5 <= number(s.get("duration_s")) <= 180, "duration must be 5 to 180 seconds")


def research(f, s, d):
    factual = s.get("factual", True)
    text(f, "01-research/research.md", 200 if factual else 80)
    sources = data(f, "01-research/sources.json", list)
    need(sources or not factual, "no sources recorded")
    for x in sources:
        need(isinstance(x, dict), "each source is an object")
        string(x.get("claim"), "claim")
        need(re.match(r"https?://[^\s/]+\.[^\s]+$", string(x.get("url"), "url")), "every source needs a web address")


def hook(f, s, d):
    h = data(f, "02-script/hooks.json")
    c = entries(h.get("candidates"), "candidates")
    need(len(c) >= 3, "write at least three hooks")
    seen = set()
    for x in c:
        line = " ".join(words(string(x.get("line"), "hook line")))
        string(x.get("visual"), "first visual")
        need(line not in seen, "two hooks are the same")
        seen.add(line)
        need(1 <= number(x.get("clarity")) <= 5 and 1 <= number(x.get("originality")) <= 5, "score clarity and originality 1 to 5")
    chosen = h.get("chosen")
    need(type(chosen) is int and 0 <= chosen < len(c), "mark the chosen hook by index")


def script(f, s, d):
    said = spoken(f)
    n = len(words(said))
    if not narrated(s):
        need(n >= 3, "write the on-screen text")
        return
    dense = sum(1 for w in words(said) if textnorm.unspaced(w[0])) > n / 2  # counted per character
    low, high, usual = (2.5, 9, 5) if dense else (1.4, 3.3, 2.5)
    need(d * low <= n <= d * high, "%d spoken words does not fit %.0fs (about %d fit)" % (n, d, d * usual))
    need(len(re.findall(r"[.!?。！？।؟]", said)) >= 2, "a script needs at least two sentences")
    h = data(f, "02-script/hooks.json")
    line = words(h["candidates"][h["chosen"]]["line"])
    need(coverage(line, words(said)[:len(line) + 8]) >= 0.6, "the script does not open with the chosen hook")


def direction(f, s, d):
    t = text(f, "03-creative-direction/creative-brief.md", 200)
    sections = {m[0].strip().lower(): m[1].strip() for m in re.findall(r"^#+\s*(.+)$\n((?:(?!^#).*\n?)*)", t, re.M)}
    bodies = []
    for name in ("art direction", "palette", "type", "characters", "camera", "motion"):
        body = next((v for k, v in sections.items() if k.startswith(name) and v), "")
        need(body, "the brief needs a filled '%s' section" % name)
        bodies.append(body.lower())
    need(len(set(bodies)) == len(bodies), "brief sections repeat each other")


def voiceover(f, s, d):
    t = data(f, "04-voiceover/word-timestamps.json")
    source = t.get("source")
    if not narrated(s):
        need(source == "beats", "without narration, set source to 'beats' and list beats")
        timed(t.get("beats"), d, "beat", contiguous=True)
        return
    need(source in ("measured", "forced-aligned", "sentence", "estimated"), "say how the times were obtained")
    wav = inside(f, "04-voiceover/voiceover.wav")
    media.decode(wav)
    length = media.seconds(wav)
    need(d * 0.8 <= length <= d + 0.3, "narration is %.2fs for a %.0fs video" % (length, d))
    need(media.mean_volume(wav) > -50, "narration is silent")
    timed(t.get("words"), length, "word", gap=0.08)
    for w in t["words"]:
        string(w.get("word"), "word")
    got = words(" ".join(w["word"] for w in t["words"]))
    need(coverage(words(spoken(f)), got) >= 0.9, "timed words do not match the script")
    problems = speech.verify(wav, spoken(f), t["words"], s.get("language", "english"))
    need(not problems, "; ".join(problems))


def storyboard(f, s, d):
    scenes = data(f, "05-storyboard/storyboard.json").get("scenes")
    timed(scenes, d, "scene", contiguous=True)
    for i, x in enumerate(scenes):
        need(x.get("scene") == i + 1, "number scenes 1, 2, 3 in order")
        for key in ("purpose", "visual", "animation", "camera"):
            string(x.get(key), "scene %d %s" % (i + 1, key))
    need(len({x["visual"].strip().lower() for x in scenes}) > 1 or len(scenes) == 1, "every scene shows the same thing")
    if not narrated(s):
        return
    board = words(" ".join(str(x.get("narration", "")) for x in scenes))
    said = words(spoken(f))
    need(coverage(said, board) >= 0.95 and coverage(board, said) >= 0.95, "scene narration differs from the script")
    timing = data(f, "04-voiceover/word-timestamps.json")["words"]
    flat = [(w, t["start"]) for w, t in textnorm.stamped(timing)]
    pairs = dict(speech.matches(board, [w for w, _ in flat]))
    at = 0
    for x in scenes:
        n = len(words(str(x.get("narration", ""))))
        if n and at in pairs:
            start = flat[pairs[at]][1]
            need(x["start"] - 0.6 <= start <= x["end"], "scene %d narration is spoken at %.2fs, outside the scene" % (x["scene"], start))
        at += n


def asset_ok(p, name):
    kind = p.suffix.lower()
    if kind in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".mp4", ".mov", ".webm", ".wav", ".mp3", ".m4a", ".aac", ".flac"):
        media.decode(p)
    elif kind == ".svg":
        need("<svg" in p.read_text(errors="ignore")[:2000], "%s is not an SVG" % name)
    elif kind == ".json":
        try:
            json.loads(p.read_text())
        except ValueError:
            raise Bad("%s is not valid JSON" % name)


def assets(f, s, d):
    for x in entries(data(f, "06-assets/asset-manifest.json").get("assets"), "assets"):
        p = inside(f, x.get("file"))
        string(x.get("origin"), "asset origin")
        string(x.get("license"), "asset license")
        asset_ok(p, x["file"])


def file_offset(scene, first):
    """Where in its render a scene starts: declared as "offset" (head handles, reuse), else in timeline order."""
    return number(scene.get("offset", scene["start"] - first))


def animation(f, s, d):
    from project import digest
    plan = data(f, "07-animation/animation-timeline.json")
    inside(f, plan.get("composition"))
    scenes = plan.get("scenes")
    timed(scenes, d, "scene", contiguous=True)
    board = data(f, "05-storyboard/storyboard.json")["scenes"]
    need([x.get("scene") for x in scenes] == [x.get("scene") for x in board], "scenes differ from the storyboard")
    for a, b in zip(scenes, board):
        need(abs(a["start"] - b["start"]) <= 0.1 and abs(a["end"] - b["end"]) <= 0.1, "scene %s timing differs from the storyboard" % a["scene"])
        need(a.get("source_sha256") == digest(inside(f, a.get("source"))), "scene %s was not rendered from the current source" % a["scene"])
    for name in sorted({x.get("file") for x in scenes}):
        p = inside(f, name)
        media.decode(p)
        width, height, fps = media.picture(p)
        need(abs(width / height - s["width"] / s["height"]) <= 0.01, "%s has the wrong aspect ratio" % name)
        need(s.get("allow_upscale") or (width >= s["width"] and height >= s["height"]), "%s is %dx%d; render at %dx%d" % (name, width, height, s["width"], s["height"]))
        need(fps >= s["fps"] - 0.01, "%s is %.0f fps, below %d" % (name, fps, s["fps"]))
        used = [x for x in scenes if x.get("file") == name]
        first = min(x["start"] for x in used)
        span = max(file_offset(x, first) + x["end"] - x["start"] for x in used)
        need(media.seconds(p) >= span - 0.15, "%s is shorter than its scenes" % name)


def editing(f, s, d):
    edl = data(f, "08-editing/edit-decision-list.json")
    clips = entries(edl.get("clips"), "clips")
    out = inside(f, edl.get("output"))
    media.decode(out)
    need(abs(media.seconds(out) - d) <= 0.5, "the edit is %.2fs, not %.2fs" % (media.seconds(out), d))
    plan = data(f, "07-animation/animation-timeline.json")
    renders = {x["file"] for x in plan["scenes"]}
    begins = {name: min(x["start"] for x in plan["scenes"] if x["file"] == name) for name in renders}
    at, placed = 0.0, []
    for i, c in enumerate(clips):
        source = inside(f, c.get("file"))
        a, b = number(c.get("in")), number(c.get("out"))
        need(0 <= a < b <= media.seconds(source) + 0.1, "clip range does not fit %s" % c["file"])
        fade = number(c.get("transition_s", 0))
        need(0 <= fade < b - a and (i or not fade), "clip %d has an impossible transition" % (i + 1))
        at -= fade
        if c["file"] in begins:  # the timeline says which part of a render belongs where
            need(any(x["start"] - fade - 0.15 <= at < x["end"] and abs(a - (file_offset(x, begins[c["file"]]) + at - x["start"])) <= fade + 0.15
                     for x in plan["scenes"] if x["file"] == c["file"]),
                 "clip %d shows %s from %.2fs at %.2fs of the video, which is not where the timeline puts it" % (i + 1, c["file"], a, at))
        placed.append((source, a, b - a, at, fade))
        at += b - a
    need(abs(at - d) <= 0.1, "the clips add up to %.2fs, not %.2fs" % (at, d))
    need(renders <= {c["file"] for c in clips}, "the edit leaves out rendered scenes")
    for i, (source, a, length, start, fade) in enumerate(placed):
        after = placed[i + 1][4] if i + 1 < len(placed) else 0
        for part in (0.25, 0.5, 0.75):
            offset = fade + (length - fade - after) * part
            need(media.same_picture(media.frame(source, a + offset), media.frame(out, start + offset)),
                 "the edit does not show clip %d at %.2fs" % (i + 1, start + offset))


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


def attach_words(cues, timing):
    """Timed words for each cue, for highlighting. When they do not line up one to one the cue is shown whole."""
    for c in cues:
        shown = [t for t in c["text"].split() if textnorm.split(t)]
        inside_cue = [w for w in timing if c["start"] - 0.02 <= (w["start"] + w["end"]) / 2 < c["end"] + 0.02]
        c["words"] = [dict(w, word=t) for w, t in zip(inside_cue, shown)] if len(shown) == len(inside_cue) == len(c["text"].split()) else []
    return cues


def captions(f, s, d):
    cues = parse_srt(text(f, "10-captions/captions.srt"))
    timed(cues, d, "caption", gap=0.001)
    for c in cues:
        need(c["end"] - c["start"] >= 0.25 and len(c["text"]) <= 84, "caption too brief or too long: %r" % c["text"][:40])
    if not narrated(s):
        return
    timing = data(f, "04-voiceover/word-timestamps.json")["words"]
    shown = words(" ".join(c["text"] for c in cues))
    heard = [(w, t["start"]) for w, t in textnorm.stamped(timing)]
    need(coverage([w for w, _ in heard], shown) >= 0.97 and coverage(shown, [w for w, _ in heard]) >= 0.97,
         "captions differ from the spoken words")
    said = words(spoken(f))
    need(coverage(said, shown) >= 0.9 and coverage(shown, said) >= 0.9, "captions differ from the script")
    pairs = dict(speech.matches(shown, [w for w, _ in heard]))
    at = 0
    for c in cues:
        if at in pairs:
            need(abs(c["start"] - heard[pairs[at]][1]) <= 0.3, "caption %r is out of sync" % c["text"][:30])
        at += len(words(c["text"]))


def sound(f, s, d):
    cues = data(f, "09-sound-design/sound-cues.json").get("cues")
    need(isinstance(cues, list), "cues must be a list")
    for c in cues:
        need(isinstance(c, dict) and 0 <= number(c.get("time")) < d, "a cue is outside the video")
        p = inside(f, c.get("file"))
        media.decode(p)
        need(media.mean_volume(p) > -60, "%s is silent" % c["file"])
        number(c.get("gain_db"))
    mix = inside(f, "09-sound-design/mix.wav")
    media.decode(mix)
    need(abs(media.seconds(mix) - d) <= 0.5, "the mix length differs from the video")
    need(media.mean_volume(mix) > -50, "the mix is silent")
    need(media.clipped_share(mix) <= 0.001, "the mix is clipped")
    if narrated(s):
        need(media.follows(inside(f, "04-voiceover/voiceover.wav"), mix) >= 0.75, "the mix does not contain the narration")
    else:
        need(cues, "a video with sound needs at least one cue")


def caption_top(cues, scale):
    """Rows (of 160) that no burned caption can reach."""
    size = 78 * scale  # pixels on a 1080x1920 picture
    per_line = max(1, int(900 / (0.55 * size)))
    lines = max((-(-len(c["text"]) // per_line) + 1 for c in cues), default=2)
    return max(40, int(160 * (0.78 - lines * size * 1.2 / 1920)))


def same_video(a, b, d, rows=160):
    """Compare the top part of the picture (above captions) at several moments."""
    for part in (0.1, 0.3, 0.5, 0.7, 0.9):
        x, y = media.frame(a, d * part), media.frame(b, d * part)
        need(media.same_picture(x[:90 * rows], y[:90 * rows]), "final.mp4 does not match the edit at %.1fs" % (d * part))


def render(f, s, d):
    final = inside(f, "13-final/final.mp4")
    silent = s["audio_mode"] == "silent"
    failed = [n for n, ok, _ in validate_export.check(str(final), d, s["fps"], s.get("allow_freeze", False), s["width"], s["height"], silent) if not ok]
    need(not failed, "export checks failed: " + ", ".join(failed))
    from project import digest, export_record
    info = data(f, "13-final/export-info.json")
    need(info.get("output_sha256") == digest(final), "final.mp4 is not the file finalize_export.py wrote; run it")
    need(info.get("made_from") == export_record(f, s), "final.mp4 was exported from older files or settings; run finalize_export.py")
    edit = inside(f, data(f, "08-editing/edit-decision-list.json")["output"])
    width, height, _ = media.picture(edit)
    need(s.get("allow_upscale") or (width >= s["width"] and height >= s["height"]), "the source is smaller than the export")
    need(info.get("native") == (width >= s["width"] and height >= s["height"]), "export-info.json misstates native resolution")
    cues = parse_srt(text(f, "10-captions/captions.srt")) if s["captions"] == "burned" else []
    same_video(edit, final, d, caption_top(cues, s.get("caption_scale", 1.0)) if cues else 160)
    if not silent:
        need(media.follows(inside(f, "09-sound-design/mix.wav"), final) >= 0.9, "final.mp4 does not carry the sound mix")
    if cues:
        for c in cues:
            at = (c["start"] + c["end"]) / 2
            x, y = media.frame(edit, at, 108, 192), media.frame(final, at, 108, 192)
            band = slice(108 * 115, 108 * 160)
            changed = sum(1 for p, q in zip(x[band], y[band]) if abs(p - q) > 40)
            need(changed >= 40, "no burned caption visible at %.2fs" % at)


REQUIRED = {"content_review": ["facts", "hook", "script", "story", "narration", "pacing", "payoff", "originality"],
            "visual_review": ["animation", "graphics", "consistency", "camera", "transitions", "type", "captions", "composition", "lighting"],
            "technical_review": ["encoding", "audio sync", "caption sync", "playback"]}


def review(stage, f, s, d):
    from project import digest
    r = data(f, STAGES[stage][2][0])
    final = inside(f, "13-final/final.mp4")
    need(r.get("reviewed_sha256") == digest(final), "review is not of the current final.mp4")
    ev = data(f, "12-quality-control/evidence.json")
    need(ev.get("final_sha256") == digest(final), "run qc.py again: the evidence is for another file")
    frames = {x["id"]: x for x in ev.get("frames", [])}
    for x in frames.values():
        need(digest(inside(f, x["file"])) == x["sha256"], "an evidence frame was altered")
    checks = {str(c.get("name", "")).lower(): c for c in entries(r.get("checks"), "checks")}
    seen, cited = set(), set()
    for name in REQUIRED[stage]:
        need(name in checks, "missing check: " + name)
        c = checks[name]
        need(c.get("result") == "pass", "check '%s' is %s" % (name, c.get("result", "unverified")))
        finding = string(c.get("finding"), "finding for " + name)
        need(len(finding) >= 30 and len(finding.split()) >= 6, "check '%s' needs a specific finding" % name)
        need(finding.lower() not in seen, "the same finding is repeated")
        seen.add(finding.lower())
        ids, times = c.get("frames", []), c.get("times", [])
        need(isinstance(ids, list) and isinstance(times, list) and (ids or times), "check '%s' cites no frame or time" % name)
        need(all(i in frames for i in ids), "check '%s' cites a frame that does not exist" % name)
        need(all(0 <= number(t) <= d for t in times), "check '%s' cites a time outside the video" % name)
        if stage == "visual_review":
            need(ids, "visual check '%s' must cite frames" % name)
        cited |= set(ids)
    if stage == "visual_review":
        scenes = {frames[i].get("scene") for i in cited}
        need({x.get("scene") for x in frames.values()} <= scenes, "some scenes were not inspected")
    if stage == "technical_review":
        need(not ev.get("problems"), "measured problems: %s" % ev.get("problems"))
    for x in r.get("defects", []):
        need(isinstance(x, dict) and x.get("severity") in ("material", "minor"), "defect severity must be 'material' or 'minor'")
        need(x.get("severity") != "material" or x.get("resolved") is True, "unresolved material defect: %s" % x.get("note"))


def corrections(f, s, d):
    from project import digest
    c = data(f, "12-quality-control/corrections.json")
    need(isinstance(c.get("corrections"), list), "list the corrections (empty if none were needed)")
    need(c.get("final_sha256") == digest(inside(f, "13-final/final.mp4")), "final_sha256 does not match final.mp4")


def delivery(f, s, d):
    t = text(f, "13-final/publish.md", 60)
    for platform in ("youtube", "instagram", "tiktok"):
        m = re.search(r"^#+[^\n]*%s[^\n]*\n((?:(?!^#+ ).*\n?)*)" % platform, t, re.I | re.M)
        need(m and len(words(m[1])) >= 4, "publish.md needs posting text for " + platform)
    cover = inside(f, "13-final/cover.png")
    need(cover.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n", "cover.png is not a PNG")
    width, height, _ = media.picture(cover)
    need(width >= 1080 and abs(width / height - s["width"] / s["height"]) <= 0.01, "cover.png must be vertical and at least 1080 wide")
    if s["captions"] != "none":
        need(text(f, "13-final/captions.srt") == text(f, "10-captions/captions.srt"), "delivered captions differ from the used ones")


CHECKS = {"request": request, "research": research, "hook": hook, "script": script, "direction": direction,
          "voiceover": voiceover, "storyboard": storyboard, "assets": assets, "animation": animation,
          "editing": editing, "captions": captions, "sound": sound, "render": render,
          "corrections": corrections, "delivery": delivery}


def check(folder, stage, state):
    """List of problems; empty means the stage's artifacts are acceptable."""
    folder = Path(folder)
    try:
        duration = number(state.get("duration_s"))
        if stage in REQUIRED:
            review(stage, folder, state, duration)
        else:
            CHECKS[stage](folder, state, duration)
    except (Bad, media.MediaError, speech.SpeechError) as e:
        return [str(e)]
    except (OSError, KeyError, TypeError, AttributeError, ValueError, IndexError) as e:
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
    problems = {s: e for s in stages for e in [check(x.folder, s, state)] if e}
    print(json.dumps({"checked": stages, "problems": problems}, indent=1))
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
