"""ffprobe and ffmpeg helpers that never hide a failed process."""
import array, json, math, re, subprocess, sys


class MediaError(ValueError):
    pass


def run(args, timeout=3600, binary=False):
    try:
        p = subprocess.run(args, capture_output=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise MediaError("%s could not run: %s" % (args[0], e))
    err = p.stderr.decode(errors="replace")
    if p.returncode != 0:
        raise MediaError("%s failed: %s" % (args[0], err.strip().splitlines()[-1:] or p.returncode))
    p.stderr, p.stdout = err, p.stdout if binary else p.stdout.decode(errors="replace")
    return p


def probe(path):
    data = json.loads(run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)]).stdout)
    streams = {}
    for s in data.get("streams", []):
        streams.setdefault(s.get("codec_type"), s)
    return streams, data.get("format", {})


def seconds(path):
    try:
        return float(probe(path)[1]["duration"])
    except (KeyError, ValueError):
        raise MediaError("no duration in %s" % path)


def picture(path):
    """(width, height, fps) of the video stream."""
    v = probe(path)[0].get("video")
    if not v:
        raise MediaError("%s has no picture" % path)
    num, den = (v.get("avg_frame_rate") or "0/1").split("/")
    return v["width"], v["height"], float(num) / float(den) if float(den) else 0.0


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


def frame(path, at, width=90, height=160):
    """One small grayscale frame as bytes, for comparing pictures."""
    out = run(["ffmpeg", "-v", "error", "-ss", "%.3f" % max(at, 0), "-i", str(path), "-frames:v", "1",
               "-vf", "scale=%d:%d" % (width, height), "-pix_fmt", "gray", "-f", "rawvideo", "-"], binary=True).stdout
    if len(out) != width * height:
        raise MediaError("no frame at %.2fs in %s" % (at, path))
    return out


def difference(a, b):
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)


def correlation(a, b):
    n = min(len(a), len(b))
    if n < 2:
        return 0.0
    ma, mb = sum(a[:n]) / n, sum(b[:n]) / n
    top = sum((a[i] - ma) * (b[i] - mb) for i in range(n))
    below = math.sqrt(sum((a[i] - ma) ** 2 for i in range(n)) * sum((b[i] - mb) ** 2 for i in range(n)))
    return top / below if below else 0.0


def same_picture(a, b):
    """True when two frames show the same thing, allowing re-encoding and a color grade.

    A low average difference is not enough: two title cards with different words share most pixels.
    """
    changed = sum(1 for x, y in zip(a, b) if abs(x - y) > 48) / len(a)
    return (changed <= 0.004 and difference(a, b) <= 8) or correlation(a, b) >= 0.97


def pcm(path, rate=8000):
    out = run(["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(rate), "-f", "s16le", "-"], binary=True).stdout
    data = array.array("h", out[:len(out) // 2 * 2])
    if sys.byteorder == "big":
        data.byteswap()
    return data


def envelope(samples, rate=8000, step=0.05):
    n = int(rate * step)
    return [math.sqrt(sum(x * x for x in samples[i:i + n]) / n) for i in range(0, len(samples) - n + 1, n)]


def follows(reference, mixed):
    """How closely the loudness shape of `reference` is present in `mixed` (0 to 1)."""
    a, b = pcm(reference), pcm(mixed)
    shape = correlation(envelope(a), envelope(b))
    # steady sound has a flat loudness shape, so also compare the waveforms themselves
    return shape if shape >= 0.9 else max(shape, correlation(a, b))


def clipped_share(path):
    s = pcm(path, 48000)
    return sum(1 for x in s if x >= 32700 or x <= -32700) / max(len(s), 1)
