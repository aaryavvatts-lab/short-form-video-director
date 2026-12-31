"""Discovery, environment detection and availability. Standard library only."""
import glob, json, os, re, shutil, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BANNED_AUTOMATIC = {
    "posts to accounts": r"^(automate-.*|post-scheduler|publish|remotion-shorts-skill)$",
    "reads browser cookies": r"^(content-team|ig-competitor-research|video-breakdown-criscatalyst|transcribe-criscatalyst|motion-director|watch-video)$",
    "ships unverified programs": r"^short-editing$",
    "changes settings or schedules jobs": r"^(studio-setup|setup-melodic|morning-debrief|setup-api-key)$",
}
KEYS = ("ELEVENLABS_API_KEY", "FAL_KEY", "HEYGEN_API_KEY", "NOIZ_API_KEY")
APPS = {"blender": ["/Applications/Blender*.app"],
        "premiere": ["/Applications/Adobe Premiere*", "/Applications/*/Adobe Premiere*"],
        "after_effects": ["/Applications/Adobe After Effects*", "/Applications/*/Adobe After Effects*"],
        "resolve": ["/Applications/DaVinci Resolve*", "/Applications/*/DaVinci Resolve*"],
        "final_cut": ["/Applications/Final Cut Pro*.app"],
        "chrome": ["/Applications/Google Chrome.app", str(Path.home() / ".cache/puppeteer/chrome*"),
                   str(Path.home() / "Library/Caches/ms-playwright/chromium*")]}
MINIMUM = {"python": (3, 9), "node": (22, 0), "ffmpeg": (6, 0)}


def config():
    f = ROOT / "local" / "config.json"
    try:
        return json.loads(f.read_text())
    except (OSError, ValueError):
        return {}


def frontmatter(path):
    """name and description from a SKILL.md header, including folded and quoted values."""
    try:
        text = Path(path).read_text(errors="ignore")
    except OSError:
        return {}
    m = re.match(r"\ufeff?\s*---[ \t]*\n(.*?)\n---", text, re.S)
    if not m:
        return {}
    out, key = {}, None
    for line in m[1].split("\n"):
        k = re.match(r"^([A-Za-z_-]+):\s*(.*)$", line)
        if k:
            key = k[1]
            value = k[2].strip()
            out[key] = "" if re.match(r"^[>|][+-]?$", value) else value
        elif key and line.startswith((" ", "\t")):
            out[key] = (out[key] + " " + line.strip()).strip()
    return {k: v.strip().strip("\"'").strip() for k, v in out.items()}


def skill_roots():
    """Folders that hold one skill per subfolder: (folder, namespace)."""
    roots = []
    env = os.environ.get("SKILLS_DIR")
    for d in (env.split(os.pathsep) if env else config().get("skill_dirs", [])):
        roots.append((Path(d), ""))
    if not roots and (ROOT.parent / ROOT.name / "SKILL.md").exists():
        roots.append((ROOT.parent, ""))
    manifest = config().get("plugin_manifest")
    if manifest and Path(manifest).exists() and not env:
        for key, installs in json.loads(Path(manifest).read_text()).get("plugins", {}).items():
            for item in installs:
                roots.append((Path(item.get("installPath", "")) / "skills", key.split("@")[0]))
    return roots


def installed_skills():
    """name -> {path, description, duplicates}. Only skills with a real SKILL.md count."""
    found = {}
    for root, namespace in skill_roots():
        for f in sorted(root.glob("*/SKILL.md")):
            name = (namespace + ":" if namespace else "") + f.parent.name
            if name in found:
                found[name]["duplicates"].append(str(f.parent))
            else:
                found[name] = {"path": str(f.parent), "description": frontmatter(f).get("description", ""), "duplicates": []}
    return found


def version(command, flag="--version"):
    exe = shutil.which(command)
    if not exe:
        return None
    try:
        out = subprocess.run([exe, flag], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return None
    m = re.search(r"(\d+)\.(\d+)(\.\d+)?", out.stdout + out.stderr)
    return (m[0] if m else "unknown") if out.returncode == 0 else None


def meets(name, value):
    if name not in MINIMUM or value in (None, "unknown"):
        return value is not None
    return tuple(int(x) for x in value.split(".")[:2]) >= MINIMUM[name]


def node_tool(name):
    """A locally present command, never a download."""
    exe = shutil.which(name)
    if exe:
        return exe
    for d in [os.getcwd()] + config().get("node_projects", []):
        p = Path(d) / "node_modules" / ".bin" / name
        if p.exists():
            return str(p)
    return None


def transcriber():
    """A Python that can import faster_whisper with its model already cached, or None."""
    for exe in [config().get("asr_python"), shutil.which("python3")]:
        if exe and Path(exe).exists():
            try:
                ok = subprocess.run([exe, "-c", "import faster_whisper,numpy;faster_whisper.utils.download_model('base.en',local_files_only=True)"],
                                    capture_output=True, timeout=90).returncode == 0
            except (OSError, subprocess.TimeoutExpired):
                ok = False
            if ok:
                return exe
    return None


def node_package(name):
    """A locally installed package directory, never a download."""
    for d in [os.getcwd()] + config().get("node_projects", []):
        p = Path(d) / "node_modules" / name / "package.json"
        if p.exists():
            return str(p.parent)
    return None


def environment():
    env = {"python": version("python3"), "node": version("node"), "npm": version("npm"), "npx": version("npx"),
           "ffmpeg": version("ffmpeg", "-version"), "ffprobe": version("ffprobe", "-version"),
           "say": shutil.which("say"), "manim": version("manim"),
           "hyperframes": node_tool("hyperframes"), "remotion": node_tool("remotion"), "three": node_package("three"),
           "transcriber": transcriber()}
    for name, patterns in APPS.items():
        env[name] = any(glob.glob(p) for p in patterns)
    env["blender"] = env["blender"] or bool(shutil.which("blender"))
    for k in KEYS:
        env[k] = bool(os.environ.get(k))  # presence only; the value is never read out
    return env


def usable(env, need):
    if need in ("node", "ffmpeg", "python"):
        return meets(need, env.get(need))
    return bool(env.get(need))


def status(entry, installed, env):
    """(status, reason). entry is a catalog record."""
    name = entry["name"]
    if name not in installed:
        return "not_installed", "no SKILL.md found"
    missing = [n for n in entry.get("requires", []) if not usable(env, n)]
    if missing:
        return "unavailable", "needs " + ", ".join(missing)
    for why, pattern in BANNED_AUTOMATIC.items():
        if re.match(pattern, name):
            return "requires_approval", why
    if any(n in KEYS for n in entry.get("requires", [])):
        return "configured", "key present; the service has not been called"
    return "available", ""


USABLE = ("available", "configured")
