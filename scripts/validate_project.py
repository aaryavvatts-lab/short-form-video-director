#!/usr/bin/env python3
"""Check a project, find stale stages and name the next step. `--done STAGE` records a checkpoint."""
import argparse, json, re, sys
from pathlib import Path
from project import STAGES, snapshot


def seconds(t):
    h, m, s = t.replace(",", ".").split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def timing_errors(root, total):
    errs = []
    sb = root / STAGES["storyboard"][1][0]
    if sb.exists():
        end = 0.0
        for s in json.loads(sb.read_text())["scenes"]:
            if abs(s["start"] - end) > 0.05 or s["end"] <= s["start"]:
                errs.append("storyboard scene %s has a gap or overlap" % s["scene"])
            end = s["end"]
        if abs(end - total) > 0.5:
            errs.append("storyboard ends at %.2fs, requested %ss" % (end, total))
    srt = root / STAGES["captions"][1][0]
    if srt.exists():
        for a, b in re.findall(r"([\d:,]{12}) --> ([\d:,]{12})", srt.read_text()):
            if seconds(b) <= seconds(a) or seconds(b) > total + 0.5:
                errs.append("caption %s --> %s is out of range" % (a, b))
    return errs


def inspect(root: Path):
    p = json.loads((root / "project.json").read_text())
    errs, stale, done = [], [], []
    for stage, (up, files) in STAGES.items():
        rec = p["stages"][stage]
        if rec["status"] != "done":
            continue
        missing = [f for f in files if not (root / f).exists()]
        if missing:
            errs.append("%s is marked done but lacks %s" % (stage, ", ".join(missing)))
        elif rec["inputs"] != snapshot(root, stage) or any(u in stale for u in up):
            stale.append(stage)
        else:
            done.append(stage)
    nxt = next((s for s in STAGES if s not in done), None)
    return {"done": done, "stale": stale, "next": nxt, "errors": errs + timing_errors(root, p["duration_s"])}


def mark(root: Path, stage):
    p = json.loads((root / "project.json").read_text())
    up, files = STAGES[stage]
    lacking = [f for f in files if not (root / f).exists()]
    open_up = [u for u in up if p["stages"][u]["status"] != "done"]
    if lacking or open_up:
        sys.exit("cannot mark %s: missing %s, unfinished %s" % (stage, lacking, open_up))
    p["stages"][stage] = {"status": "done", "inputs": snapshot(root, stage)}
    (root / "project.json").write_text(json.dumps(p, indent=1))


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("project")
    a.add_argument("--done", choices=list(STAGES))
    args = a.parse_args()
    if args.done:
        mark(Path(args.project), args.done)
    r = inspect(Path(args.project))
    print(json.dumps(r, indent=1))
    sys.exit(1 if r["errors"] else 0)
