#!/usr/bin/env python3
"""Check a delivery file against the output contract. Exit 0 only if every check passes."""
import argparse, json, re, sys
from pathlib import Path
import media
from request import RESOLUTIONS, FPS

SPEC = {"video": "h264", "pix_fmt": "yuv420p", "audio": "aac", "rate": "48000", "tolerance": 0.5,
        "lufs": (-16.0, -12.0), "true_peak": -1.0, "max_black": 0.5, "max_freeze": 2.5, "max_silence": 4.0}


def faststart(path):
    """True when the index (moov) comes before the media data."""
    with open(path, "rb") as f:
        while True:
            head = f.read(8)
            if len(head) < 8:
                return False
            size, kind = int.from_bytes(head[:4], "big"), head[4:]
            if kind in (b"moov", b"mdat"):
                return kind == b"moov"
            if size == 1:
                size = int.from_bytes(f.read(8), "big") - 8
            if size < 8:
                return False
            f.seek(size - 8, 1)


def loudness(path):
    log = media.filtered(path, "a", "ebur128=peak=true")
    summary = log[log.rindex("Summary:"):]
    return (float(re.search(r"I:\s+(-?[\d.]+) LUFS", summary)[1]),
            float(re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", summary)[1]))


def check(path, seconds, fps=None, allow_freeze=False, width=1080, height=1920, silent=False):
    """List of (name, passed, detail). A check that cannot run is a failure."""
    out = []

    def test(name, fn):
        try:
            ok, detail = fn()
        except (media.MediaError, OSError, KeyError, ValueError, ZeroDivisionError, TypeError) as e:
            ok, detail = False, str(e)
        out.append((name, bool(ok), str(detail)))
        return ok

    if not test("file exists", lambda: (Path(path).is_file() and Path(path).stat().st_size > 0, path)):
        return out
    try:
        streams, _ = media.probe(path)
    except (media.MediaError, ValueError) as e:
        return out + [("readable media", False, str(e))]
    v, a = streams.get("video"), streams.get("audio")
    wanted = bool(v and not a) if silent else bool(v and a)
    test("streams match the production mode", lambda: (wanted, sorted(streams)))
    if not wanted:
        return out

    def rate():
        value = media.picture(path)[2]
        allowed = (fps,) if fps else FPS
        return any(abs(value - x) < 0.01 for x in allowed), "%.3f" % value

    test("resolution %dx%d" % (width, height), lambda: ((v["width"], v["height"]) == (width, height), "%sx%s" % (v["width"], v["height"])))
    test("square pixels", lambda: (v.get("sample_aspect_ratio", "1:1") in ("1:1", "0:1"), v.get("sample_aspect_ratio")))
    test("video h264 yuv420p", lambda: (v["codec_name"] == SPEC["video"] and v["pix_fmt"] == SPEC["pix_fmt"], "%s %s" % (v["codec_name"], v.get("pix_fmt"))))
    test("frame rate", rate)
    test("video length", lambda: (abs(float(v["duration"]) - seconds) <= SPEC["tolerance"], v["duration"]))
    test("faststart", lambda: (faststart(path), "index before media"))
    test("decodes cleanly", lambda: (media.decode(path) is None, "ok"))

    def gaps(kind, expression, pattern, label):
        found = re.findall(pattern, media.filtered(path, kind, expression))
        return not found, "%s at %s" % (label, found[:3]) if found else "none"

    if not silent:
        test("audio aac 48 kHz", lambda: (a["codec_name"] == SPEC["audio"] and a["sample_rate"] == SPEC["rate"], "%s %s" % (a["codec_name"], a.get("sample_rate"))))
        test("audio length", lambda: (abs(float(a["duration"]) - seconds) <= SPEC["tolerance"], a["duration"]))
        test("streams end together", lambda: (abs(float(v["duration"]) - float(a["duration"])) <= 0.2, "%s vs %s" % (v["duration"], a["duration"])))
        test("loudness -16 to -12 LUFS", lambda: (SPEC["lufs"][0] <= loudness(path)[0] <= SPEC["lufs"][1], loudness(path)[0]))
        test("true peak at or under -1 dB", lambda: (loudness(path)[1] <= SPEC["true_peak"], loudness(path)[1]))
        test("no silent gap", lambda: gaps("a", "silencedetect=noise=-50dB:d=%s" % SPEC["max_silence"], r"silence_start: (-?[\d.]+)", "silence"))
    test("no black gap", lambda: gaps("v", "blackdetect=d=%s:pix_th=0.05" % SPEC["max_black"], r"black_start:(-?[\d.]+)", "black"))
    if not allow_freeze:
        test("no frozen stretch", lambda: gaps("v", "freezedetect=n=-60dB:d=%s" % SPEC["max_freeze"], r"freeze_start: (-?[\d.]+)", "frozen"))
    return out


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("video")
    a.add_argument("--seconds", type=float, required=True)
    a.add_argument("--fps", type=int, choices=FPS)
    a.add_argument("--resolution", choices=list(RESOLUTIONS), default="1080p")
    a.add_argument("--silent", action="store_true", help="intentionally no audio stream")
    a.add_argument("--allow-freeze", action="store_true")
    a.add_argument("--report")
    x = a.parse_args()
    w, h = RESOLUTIONS[x.resolution]
    results = check(x.video, x.seconds, x.fps, x.allow_freeze, w, h, x.silent)
    for name, ok, detail in results:
        print("PASS" if ok else "FAIL", name, "" if ok else "(%s)" % detail)
    passed = all(ok for _, ok, _ in results)
    if x.report:
        Path(x.report).write_text(json.dumps({"file": x.video, "passed": passed, "checks": [
            {"name": n, "result": "pass" if ok else "fail", "evidence": d} for n, ok, d in results]}, indent=1))
    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    main()
