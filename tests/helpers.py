import json, shutil, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

HAVE_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))
ENV = {"python": "3.11.0", "node": "22.1.0", "npm": "10.0.0", "npx": "10.0.0", "ffmpeg": "7.0", "ffprobe": "7.0",
       "say": "/usr/bin/say", "manim": None, "hyperframes": "/x/hyperframes", "remotion": None, "chrome": True,
       "blender": False, "premiere": False, "after_effects": False, "resolve": False, "final_cut": False,
       "ELEVENLABS_API_KEY": False, "FAL_KEY": False, "HEYGEN_API_KEY": False, "NOIZ_API_KEY": False}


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
