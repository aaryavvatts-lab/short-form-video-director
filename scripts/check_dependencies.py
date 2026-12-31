#!/usr/bin/env python3
"""Report what this machine can do. Looks only; installs nothing and calls no service."""
import sys
import lib

env = lib.environment()
for name, value in env.items():
    if name in lib.KEYS:
        state = "configured (not tested)" if value else "not configured"
    elif not value:
        state = "not installed"
    elif name in lib.MINIMUM and not lib.meets(name, value):
        state = "%s, below %d.%d" % ((value,) + lib.MINIMUM[name])
    else:
        state = "installed" + (" " + value if isinstance(value, str) and value[:1].isdigit() else "")
    if name == "transcriber" and not value:
        state = "not available: narrated videos cannot be verified (needs faster-whisper with a cached model)"
    print("%-20s %s" % (name, state))
if not (lib.usable(env, "ffmpeg") and env["ffprobe"]):
    sys.exit("ffmpeg 6+ and ffprobe are required")
