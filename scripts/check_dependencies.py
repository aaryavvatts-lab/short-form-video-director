#!/usr/bin/env python3
"""Report which tools, apps and keys are present. Exit 1 if rendering is impossible."""
import sys
import lib

env = lib.environment()
for k, v in env.items():
    print("%-20s %s" % (k, "present" if v else "missing"))
sys.exit(0 if env["ffmpeg"] and env["ffprobe"] else 1)
