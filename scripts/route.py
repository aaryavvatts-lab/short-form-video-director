#!/usr/bin/env python3
"""Turn a plain request into a production plan with one owner per stage."""
import argparse, json, re, sys
import lib

LANES = {
    "research": ["topics", "video-ideation", "remarkable-ideas", "trend-report", "yt-research", "content-ideas",
                 "viral-short-form-ideas", "trend-radar", "niche-finder", "creator-teardown"],
    "hook": ["hooks", "virality-ootto", "viral-hooks-rediumvex", "social-video-hooks", "viral-reel-playbook",
             "viral-hooks-vyralcontent", "viral-hooks-fetchproof"],
    "script": ["scriptwriting", "narration", "script-coach", "reel-script", "screenwriting-beats", "viral-short-form",
               "script-writer-muhammadalinazarov", "youtube-script-writer"],
    "direction": ["video-director", "cinematic-director", "color-script", "video-shotcraft", "character-consistency"],
    "voiceover": ["text-to-speech", "tts", "tts-captjt", "create-audio", "narrate", "voice-direction"],
    "storyboard": ["storyboard-chefy3x", "storyboard", "shot-list", "scene-breakdown", "storyboard-samgutentag",
                   "directing-cinematic-storyboards"],
    "editing": ["video-editing", "everything-video-editing", "edit-video", "cutting-rhythm", "video-editing-agenticluke"],
    "captions": ["remotion-captions", "captions-overlay", "captions", "editor-captions", "transcribe"],
    "sound": ["procedural-sfx", "sound-effects", "sound-design", "sound-design-salomonmuriel", "editor-sfx-sparse"],
    "render": ["ffmpeg-skill", "ffmpeg", "ffmpeg-usage", "remotion-render"],
    "qc": ["video-check", "review-loop", "export-checklist", "video-debug", "quality-check"],
}
# style: (pattern, primary engine chain, supporting skills)
STYLES = [
    ("blender", r"\bblender\b", ["blender-director", "lowpoly-shorts", "hyperframes"],
     ["blender-animation", "blender-rendering", "threejs-impl-animation", "threejs-impl-lighting"]),
    ("3d", r"\b3[- ]?d\b|low[- ]?poly", ["lowpoly-shorts", "threejs-agents-scene-builder", "hyperframes"],
     ["threejs-core-renderer", "threejs-impl-animation", "threejs-impl-lighting", "three-d-motion-principles"]),
    ("kinetic-typography", r"kinetic|typograph", ["hyperframes", "remotion-best-practices"],
     ["kinetic-reel", "gsap", "motion-doctrine"]),
    ("stickman", r"stick ?(man|figure)", ["stickman-shorts", "hyperframes"], ["stick-figure", "motion-doctrine"]),
    ("cartoon-2d", r"cartoon|2[- ]?d\b|hand[- ]drawn", ["cartoon-shorts", "code-cartoon", "hyperframes"],
     ["character-consistency", "hand-drawn-canvas-animation", "kurzgesagt"]),
    ("motion-graphics", r"motion[- ]graphic|cinematic|infographic|data", ["hyperframes", "remotion-best-practices"],
     ["motion-design", "cinematic-camera", "seam-craft"]),
    ("animated-story", r"histor|story|faceless", ["hyperframes", "remotion-best-practices"],
     ["story-animator", "faceless-shorts", "video-storytelling"]),
    ("animated-explainer", r".", ["hyperframes", "remotion-best-practices"],
     ["explainer-video", "motion-explainer", "kurzgesagt"]),
]


def duration(text, given):
    if given:
        return given
    m = re.search(r"(\d+)\s*-?\s*(seconds?|secs?|s\b|minutes?|mins?)", text, re.I)
    if not m:
        return None
    return int(m[1]) * (60 if m[2].lower().startswith("m") else 1)


def plan(text, seconds=None, env=None):
    env = env or lib.environment()
    cat = lib.catalog()
    st = lambda n: lib.status(n, cat.get(n, 0), env)
    ok = lambda names: [n for n in names if n in cat and st(n)[0] == "AVAILABLE"]
    style, _, engines, support = next(s for s in STYLES if re.search(s[1], text, re.I))
    out = {"request": text, "style": style, "duration_s": duration(text, seconds), "stages": {},
           "warnings": [], "questions": []}
    if out["duration_s"] is None:
        out["questions"].append("How long should the video be, in seconds?")
    else:
        out["narration_words"] = round(out["duration_s"] * 2.5)
    skipped = {n: "%s: %s" % st(n) for n in engines + support if n in cat and st(n)[0] != "AVAILABLE"}
    usable = ok(engines)
    if style == "blender" and not env.get("blender"):
        out["warnings"].append("Blender is not installed; falling back to a web 3D engine. Say if you would rather install it.")
    out["engine"] = usable[0] if usable else None
    if not usable:
        out["warnings"].append("No animation engine is available; stop before animation.")
    if not env.get("ffmpeg"):
        out["warnings"].append("ffmpeg is missing; rendering and checks cannot run.")
    for stage, names in LANES.items():
        found = ok(names)
        skipped.update({n: "%s: %s" % st(n) for n in names if n in cat and st(n)[0] != "AVAILABLE"})
        out["stages"][stage] = {"primary": found[0] if found else None, "supporting": found[1:2], "fallback": found[2:4]}
    out["stages"]["animation"] = {"primary": out["engine"], "supporting": ok(support)[:3], "fallback": usable[1:]}
    if not env.get("ELEVENLABS_API_KEY"):
        v = out["stages"]["voiceover"]
        v["local_fallback"] = "system voice (say)" if env.get("say") else "ask the owner for a recording"
        out["warnings"].append("No cloud voice key; using a local voice. Ask before downloading any voice model.")
    words = set(re.findall(r"[a-z]{4,}", text.lower())) - {"video", "make", "short", "animated", "second", "about", "with"}
    out["specialized"] = [n for n in ok(list(cat)) if words & set(n.split("-"))][:5]
    chosen = {s["primary"] for s in out["stages"].values() if s["primary"]}
    chosen |= {n for s in out["stages"].values() for n in s["supporting"]}
    out["selected_count"] = len(chosen)
    out["skipped"] = skipped
    return out


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("request")
    a.add_argument("--seconds", type=int)
    args = a.parse_args()
    json.dump(plan(args.request, args.seconds), sys.stdout, indent=1)
    print()
