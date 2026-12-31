#!/usr/bin/env python3
"""Technical checks on a finished MP4. Exit 1 on any failure."""
import argparse, json, re, subprocess, sys


def run(*cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def check(path, total):
    probe = json.loads(run("ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path).stdout or "{}")
    v = next((s for s in probe.get("streams", []) if s["codec_type"] == "video"), {})
    a = next((s for s in probe.get("streams", []) if s["codec_type"] == "audio"), {})
    length = float(probe.get("format", {}).get("duration", 0))
    num, den = (v.get("r_frame_rate", "0/1").split("/") + ["1"])[:2]
    fps = int(num) / max(int(den), 1)
    results = {
        "resolution 1080x1920": (v.get("width"), v.get("height")) == (1080, 1920),
        "video h264 yuv420p": v.get("codec_name") == "h264" and v.get("pix_fmt") == "yuv420p",
        "audio aac": a.get("codec_name") == "aac",
        "fps 30 or 60": round(fps, 2) in (30, 60),
        "duration within 0.5s": abs(length - total) <= 0.5,
        "decodes cleanly": not run("ffmpeg", "-v", "error", "-i", path, "-f", "null", "-").stderr.strip(),
    }
    log = run("ffmpeg", "-nostats", "-i", path, "-vf", "blackdetect=d=0.5", "-af", "ebur128=peak=true", "-f", "null", "-").stderr
    tail = log.rsplit("Summary:", 1)[-1]
    lufs = re.search(r"I:\s*(-?[\d.]+) LUFS", tail)
    peak = re.search(r"Peak:\s*(-?[\d.]+) dBFS", tail)
    results["loudness -16 to -12 LUFS"] = bool(lufs) and -16 <= float(lufs[1]) <= -12
    results["true peak at or under -1 dB"] = bool(peak) and float(peak[1]) <= -1.0
    results["no black gap over 0.5s"] = "black_start" not in log
    return results


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--seconds", type=float, required=True)
    ap.add_argument("--report")
    args = ap.parse_args()
    r = check(args.video, args.seconds)
    for k, ok in r.items():
        print("PASS" if ok else "FAIL", k)
    if args.report:
        with open(args.report, "w") as f:
            json.dump({"technical": r, "passed": all(r.values())}, f, indent=1)
    sys.exit(0 if all(r.values()) else 1)
