#!/usr/bin/env python3
"""Encode a master to the delivery spec, with two-pass loudness."""
import json, re, subprocess, sys

src, out = sys.argv[1], sys.argv[2]
base = "loudnorm=I=-14:TP=-2:LRA=11"
log = subprocess.run(["ffmpeg", "-nostats", "-i", src, "-vn", "-af", base + ":print_format=json", "-f", "null", "-"],
                     capture_output=True, text=True, check=True).stderr
m = json.loads(re.findall(r"\{[^{}]+\}", log)[-1])
second = (base + ":linear=true:measured_I={input_i}:measured_TP={input_tp}:measured_LRA={input_lra}"
          ":measured_thresh={input_thresh}:offset={target_offset}").format(**m)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
                "-af", second, "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", out], check=True)
