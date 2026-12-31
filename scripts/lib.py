"""Shared logic: catalog loading, dependency detection, availability."""
import json, os, re, shutil, glob
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS = Path(os.environ.get("SKILLS_DIR") or ROOT.parent)

# Never chosen automatically. Each needs an explicit request from the owner.
GATED = {
    "posts to accounts": r"^(automate-.*|post-scheduler|publish|remotion-shorts-skill)$",
    "reads browser cookies": r"^(content-team|ig-competitor-research|video-breakdown-criscatalyst|transcribe-criscatalyst|motion-director|watch-video)$",
    "ships unverified programs": r"^short-editing$",
    "changes settings or schedules jobs": r"^(studio-setup|setup-melodic|morning-debrief|setup-api-key)$",
}
KEYS = {"ELEVENLABS_API_KEY": "cloud voice and sound", "FAL_KEY": "cloud media generation",
        "HEYGEN_API_KEY": "cloud avatar video"}


def catalog():
    data = json.loads((ROOT / "data" / "catalog.json").read_text())
    out = {}
    for c in data["categories"]:
        for n in c["skills"]:
            out[n] = c["id"]
    extra = ROOT / "local" / "inventory.md"
    if extra.exists():
        cat = None
        for line in extra.read_text().splitlines():
            m = re.match(r"## (\d+)\.", line)
            if m:
                cat = int(m[1])
            elif cat:
                for n in re.findall(r"(?:^|\s)/([\w:.-]+)", line):
                    out.setdefault(n, cat)
    return out


def app(*patterns):
    return any(glob.glob(p) for p in patterns)


def environment():
    env = {t: bool(shutil.which(t)) for t in ("ffmpeg", "ffprobe", "node", "npx", "say")}
    env["blender"] = bool(shutil.which("blender")) or app("/Applications/Blender*.app")
    env["premiere"] = app("/Applications/Adobe Premiere*", "/Applications/*/Adobe Premiere*")
    env["after_effects"] = app("/Applications/Adobe After Effects*", "/Applications/*/Adobe After Effects*")
    env["resolve"] = app("/Applications/DaVinci Resolve*", "/Applications/*/DaVinci Resolve*")
    env["final_cut"] = app("/Applications/Final Cut Pro*.app")
    env["manim"] = bool(shutil.which("manim"))
    for k in KEYS:
        env[k] = bool(os.environ.get(k))
    return env


def requirement(name, cat):
    """Hard requirement of a skill, or None. Derived from its category and name."""
    if re.match(r"^(three-d-|procedural-blender|blender-|start-blender)", name) or (
            cat == 3 and not re.match(r"^(threejs-|lowpoly-shorts$)", name)):
        return "blender"
    if name in ("premiere-bridge", "premiere-connector", "pr-cut", "premiere-sfx-design", "openedit-premiere-computer-use"):
        return "premiere"
    if name.startswith("ae-") and name != "ae-remotion-bridge" or name in (
            "after-effects-aedev", "after-effects-scripting", "run-ae-motion", "automating-after-effects-from-code", "ae-remotion-bridge"):
        return "after_effects"
    if name == "openedit-resolve-computer-use":
        return "resolve"
    if name.startswith("manim") or name == "video-course":
        return "manim"
    if name.startswith("fal-") or name == "genmedia":
        return "FAL_KEY"
    if name.startswith("heygen-"):
        return "HEYGEN_API_KEY"
    if name.startswith("architect-") or name in ("elevenlabs", "text-to-speech", "voice-changer", "dubbing", "music",
            "sound-effects", "speech-to-text", "voice-isolator", "agents", "agents-platform", "realtime", "speech-engine"):
        return "ELEVENLABS_API_KEY"
    return None


def installed(name):
    return ":" in name or (SKILLS / name / "SKILL.md").exists()


def status(name, cat, env):
    if not installed(name):
        return "NOT INSTALLED", "no SKILL.md in the skills folder"
    need = requirement(name, cat)
    if need and not env.get(need):
        return "UNAVAILABLE", "needs " + need
    for why, rx in GATED.items():
        if re.match(rx, name):
            return "GATED", why
    return "AVAILABLE", ""
