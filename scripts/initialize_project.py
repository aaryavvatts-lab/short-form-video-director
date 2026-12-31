#!/usr/bin/env python3
"""Create projects/<name>/ with the standard folders and project.json."""
import argparse, json, re, shutil, sys
from pathlib import Path
import lib
from project import STAGES, FOLDERS


def main():
    a = argparse.ArgumentParser()
    a.add_argument("topic")
    a.add_argument("--seconds", type=int, required=True)
    a.add_argument("--root", default="projects")
    args = a.parse_args()
    slug = re.sub(r"[^a-z0-9]+", "-", args.topic.lower()).strip("-")[:48] or "video"
    d = Path(args.root) / slug
    if (d / "project.json").exists():
        sys.exit("Project exists, resume it instead: python3 scripts/validate_project.py %s" % d)
    for f in FOLDERS:
        (d / f).mkdir(parents=True, exist_ok=True)
    p = json.loads((lib.ROOT / "templates" / "project.json").read_text())
    p.update(topic=args.topic, duration_s=args.seconds)
    p["stages"] = {s: {"status": "pending", "inputs": {}} for s in STAGES}
    (d / "project.json").write_text(json.dumps(p, indent=1))
    print(d)


main()
