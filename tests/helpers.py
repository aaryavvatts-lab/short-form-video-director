import json, shutil, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

HAVE_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))
ENV = {"python": "3.11.0", "node": "22.1.0", "npm": "10.0.0", "npx": "10.0.0", "ffmpeg": "7.0", "ffprobe": "7.0",
       "say": "/usr/bin/say", "manim": None, "hyperframes": "/x/hyperframes", "remotion": None, "three": None, "chrome": True,
       "blender": False, "premiere": False, "after_effects": False, "resolve": False, "final_cut": False, "transcriber": None,
       "ELEVENLABS_API_KEY": False, "FAL_KEY": False, "HEYGEN_API_KEY": False, "NOIZ_API_KEY": False}

SCRIPT = "Leaves turn yellow in autumn. The green fades and the color underneath finally shows."


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y"] + [str(a) for a in args], check=True)


def put(folder, name, body):
    p = Path(folder) / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(body if isinstance(body, str) else json.dumps(body))
    return p


def clip(path, seconds=6, size="1080x1920", rate=30, audio=True, source="testsrc2", tone="sine=frequency=330"):
    join = ":" if "=" in source else "="
    args = ["-f", "lavfi", "-i", "%s%ss=%s:r=%d:d=%s" % (source, join, size, rate, seconds)]
    if audio:
        args += ["-f", "lavfi", "-i", "%s:duration=%s" % (tone, seconds), "-c:a", "aac", "-ar", "48000"]
    ffmpeg(*args, "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-movflags", "+faststart", path)
    return path


def voice(path, seconds=5.6, pitch=300):
    """A stand-in for narration with a speech-like loudness shape. Never accepted by a real recogniser."""
    ffmpeg("-f", "lavfi", "-i", "sine=frequency=%d:duration=%s" % (pitch, seconds),
           "-af", "volume='if(lt(mod(t,0.9),0.55),2,0.03)':eval=frame", "-ar", "48000", path)
    return path


def timing(seconds=5.6):
    words = SCRIPT.replace(".", "").split()
    step = seconds / len(words)
    return [{"word": w, "start": round(i * step, 3), "end": round((i + 1) * step - 0.01, 3)} for i, w in enumerate(words)]


class Recogniser:
    """Replaces the speech recogniser in tests: says what it is told to have heard."""

    def __init__(self, words):
        self.words = words

    def __call__(self, path, language="english"):
        return [dict(w, probability=0.95) for w in self.words]


def build(root, extra="", seconds=6, size="1080x1920"):
    """A complete project made of real media, ready to be taken through every stage."""
    import captions, initialize_project, project
    d = initialize_project.create("A %d second video about why leaves change color %s" % (seconds, extra), root=root, env=ENV)
    state = project.load(d)
    mode = state["audio_mode"]
    put(d, "01-research/research.md", "Chlorophyll breaks down in autumn and shows other pigments. " * 4)
    put(d, "01-research/sources.json", [{"claim": "chlorophyll breaks down", "url": "https://example.org/leaves"}])
    put(d, "02-script/hooks.json", {"chosen": 0, "candidates": [
        {"line": line, "visual": "a leaf", "clarity": 4, "originality": 4}
        for line in ("Leaves turn yellow in autumn", "Where does the green go", "That gold was hiding")]})
    put(d, "02-script/script.md", "# Script\n" + SCRIPT)
    put(d, "03-creative-direction/creative-brief.md", "".join(
        "# %s\nChoice for %s, written out in enough detail to be useful later.\n" % (n, n.lower())
        for n in ("Art direction", "Palette", "Type", "Characters", "Camera", "Motion")))
    words = timing()
    if mode == "narrated":
        voice(d / "04-voiceover/voiceover.wav")
        put(d, "04-voiceover/word-timestamps.json", {"source": "measured", "words": words})
        narration = [" ".join(w["word"] for w in words[:6]), " ".join(w["word"] for w in words[6:])]
    else:
        put(d, "04-voiceover/word-timestamps.json", {"source": "beats", "beats": [{"start": 0, "end": 3}, {"start": 3, "end": seconds}]})
        narration = ["", ""]
    half = words[6]["start"] if mode == "narrated" else seconds / 2
    spans = [(0, half), (half, seconds)]
    put(d, "05-storyboard/storyboard.json", {"scenes": [
        {"scene": i + 1, "start": a, "end": b, "narration": narration[i], "purpose": "explain", "visual": "leaf stage %d" % i,
         "animation": "color shift", "camera": "slow push"} for i, (a, b) in enumerate(spans)]})
    put(d, "07-animation/composition/index.html", '<div></div><link href="style.css">')
    put(d, "07-animation/composition/style.css", "div{color:red}")
    put(d, "06-assets/asset-manifest.json", {"assets": [{"file": "07-animation/composition/style.css", "origin": "written here", "license": "own work"}]})
    clip(d / "07-animation/master.mp4", seconds, size=size, audio=False)
    sha = project.digest(d / "07-animation/composition/index.html")
    put(d, "07-animation/animation-timeline.json", {"composition": "07-animation/composition/index.html", "scenes": [
        {"scene": i + 1, "file": "07-animation/master.mp4", "start": a, "end": b,
         "source": "07-animation/composition/index.html", "source_sha256": sha} for i, (a, b) in enumerate(spans)]})
    shutil.copy(d / "07-animation/master.mp4", d / "08-editing/edit.mp4")
    put(d, "08-editing/edit-decision-list.json", {"output": "08-editing/edit.mp4", "clips": [{"file": "07-animation/master.mp4", "in": 0, "out": seconds}]})
    if state["captions"] != "none":
        put(d, "10-captions/captions.srt", captions.srt(captions.cues(words, seconds)))
    if mode != "silent":
        ffmpeg("-f", "lavfi", "-i", "sine=frequency=900:duration=0.2", "-ar", "48000", d / "06-assets/pop.wav")
        put(d, "09-sound-design/sound-cues.json", {"cues": [{"time": 1.0, "file": "06-assets/pop.wav", "gain_db": -12}]})
        base = d / "04-voiceover/voiceover.wav" if mode == "narrated" else d / "06-assets/pop.wav"
        ffmpeg("-i", base, "-af", "apad" if mode == "narrated" else "aloop=loop=-1:size=9600", "-t", seconds, "-ar", "48000", d / "09-sound-design/mix.wav")
    return d


def review(d, stage, result="pass", **change):
    """A review that cites real evidence, as the reviewer is required to."""
    import project, validate_project as vp
    ev = json.loads((d / "12-quality-control/evidence.json").read_text())
    ids = [f["id"] for f in ev["frames"]]
    body = {"reviewed_sha256": project.digest(d / "13-final/final.mp4"), "reviewer": "test",
            "checks": [{"name": n, "result": result, "finding": "Inspected %s in this build and found it correct here" % n,
                        "frames": ids, "times": [1.0]} for n in vp.REQUIRED[stage]], "defects": []}
    body.update(change)
    put(d, "12-quality-control/%s.json" % stage.replace("_", "-"), body)


def produce(d, upto="delivery"):
    """Run the stages in order; raises on the first one refused."""
    import finalize_export, project, qc
    from stages import STAGES
    for stage in STAGES:
        status = project.load(d)["stages"][stage]["status"]
        if status in ("skipped", "completed"):
            continue
        if stage == "render":
            finalize_export.from_project(d)
        if stage == "content_review":
            qc.evidence(d)
        if stage.endswith("_review"):
            review(d, stage)
        if stage == "corrections":
            put(d, "12-quality-control/corrections.json", {"corrections": [], "final_sha256": project.digest(d / "13-final/final.mp4")})
        if stage == "delivery":
            put(d, "13-final/publish.md", "".join("## %s\nWhy leaves turn yellow in autumn.\n" % p for p in ("YouTube", "Instagram", "TikTok")))
            ffmpeg("-ss", "1", "-i", d / "13-final/final.mp4", "-frames:v", "1", d / "13-final/cover.png")
            if (d / "10-captions/captions.srt").exists():
                shutil.copy(d / "10-captions/captions.srt", d / "13-final/captions.srt")
        project.set_stage(d, stage, "complete")
        if stage == upto:
            break
