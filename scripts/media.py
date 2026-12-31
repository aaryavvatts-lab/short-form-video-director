"""ffprobe and ffmpeg helpers that never hide a failed process."""
import json, re, subprocess


class MediaError(ValueError):
    pass


def run(args, timeout=900):
    try:
        p = subprocess.run(args, capture_output=True, text=True, errors="replace", timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise MediaError("%s could not run: %s" % (args[0], e))
    if p.returncode != 0:
        raise MediaError("%s failed: %s" % (args[0], p.stderr.strip().splitlines()[-1:] or p.returncode))
    return p


def probe(path):
    out = run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)]).stdout
    data = json.loads(out)
    streams = {}
    for s in data.get("streams", []):
        streams.setdefault(s.get("codec_type"), s)
    return streams, data.get("format", {})


def seconds(path):
    _, fmt = probe(path)
    try:
        return float(fmt["duration"])
    except (KeyError, ValueError):
        raise MediaError("no duration in %s" % path)


def decode(path):
    errors = run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "null", "-"]).stderr.strip()
    if errors:
        raise MediaError("decode errors: " + errors.splitlines()[0])


def filtered(path, kind, expression):
    """stderr of a detection filter; kind is 'v' or 'a'."""
    other = "-an" if kind == "v" else "-vn"
    return run(["ffmpeg", "-nostats", "-i", str(path), other, "-%sf" % kind, expression, "-f", "null", "-"]).stderr


def mean_volume(path):
    m = re.search(r"mean_volume: (-?[\d.]+|-inf) dB", filtered(path, "a", "volumedetect"))
    return float(m[1]) if m else float("-inf")
