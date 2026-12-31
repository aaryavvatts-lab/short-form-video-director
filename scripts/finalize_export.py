#!/usr/bin/env python3
"""Encode a master to the delivery spec. An existing good file is replaced only by a validated one."""
import argparse, json, os, re, sys, tempfile
from pathlib import Path
import media, validate_export

TARGET = "loudnorm=I=-14:TP=-2:LRA=11"


def loudness_filter(source):
    log = media.filtered(source, "a", TARGET + ":print_format=json")
    found = re.findall(r"\{[^{}]+\}", log)
    if not found:
        raise media.MediaError("loudness analysis produced no result")
    m = json.loads(found[-1])
    if "inf" in (m["input_i"] + m["input_tp"]):
        raise media.MediaError("the audio is silent")
    return (TARGET + ":linear=true:measured_I={input_i}:measured_TP={input_tp}:measured_LRA={input_lra}"
            ":measured_thresh={input_thresh}:offset={target_offset}").format(**m)


def finalize(source, out, seconds, fps=30, allow_freeze=False):
    streams, _ = media.probe(source)
    if "video" not in streams or "audio" not in streams:
        raise media.MediaError("the master needs both a video and an audio stream")
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(out.parent), prefix=".rendering-", suffix=".mp4")
    os.close(fd)
    try:
        # fit inside the frame and pad, so nothing is stretched or cropped
        picture = ("scale=1080:1920:force_original_aspect_ratio=decrease,"
                   "pad=1080:1920:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=%d" % fps)
        media.run(["ffmpeg", "-v", "error", "-y", "-i", str(source), "-map", "0:v:0", "-map", "0:a:0",
                   "-vf", picture, "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
                   "-af", loudness_filter(source) + ",aresample=48000,apad",
                   "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", str(seconds),
                   "-movflags", "+faststart", tmp])
        failed = [(n, d) for n, ok, d in validate_export.check(tmp, seconds, fps, allow_freeze) if not ok]
        if failed:
            raise media.MediaError("export rejected: " + "; ".join("%s (%s)" % f for f in failed))
        os.replace(tmp, out)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("source")
    a.add_argument("out")
    a.add_argument("--seconds", type=float, required=True)
    a.add_argument("--fps", type=int, default=30, choices=(30, 60))
    a.add_argument("--allow-freeze", action="store_true")
    x = a.parse_args()
    try:
        finalize(x.source, x.out, x.seconds, x.fps, x.allow_freeze)
    except (media.MediaError, OSError, ValueError, KeyError) as e:
        sys.exit("not exported: %s" % e)
    print(x.out)


if __name__ == "__main__":
    main()
