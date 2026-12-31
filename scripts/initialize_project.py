#!/usr/bin/env python3
"""Create a project folder with a unique id and a readable name. Prints its path."""
import argparse, re, sys
from pathlib import Path
import project, request
from stages import FOLDERS


def create(topic, seconds, root="projects", style=None, narrated=True, fps=30):
    req = request.interpret(topic, seconds, style)
    if not topic.strip():
        raise request.RequestError("no topic")
    state = project.new_state(topic.strip(), req["seconds"], style=req["style"], narrated=narrated and req["narrated"], fps=fps)
    name = re.sub(r"[^a-z0-9]+", "-", req["topic"].lower()).strip("-")[:40] or "video"
    folder = Path(root) / ("%s-%s" % (name, state["id"]))
    folder.mkdir(parents=True)
    for f in FOLDERS:
        (folder / f).mkdir()
    project.write_json(folder / "project.json", state)
    project.set_stage(folder, "request", "complete")
    return folder


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("topic")
    a.add_argument("--seconds", type=float, required=True)
    a.add_argument("--root", default="projects")
    a.add_argument("--style")
    a.add_argument("--fps", type=int, default=30, choices=(30, 60))
    a.add_argument("--silent", action="store_true", help="no spoken narration")
    x = a.parse_args()
    try:
        print(create(x.topic, x.seconds, x.root, x.style, not x.silent, x.fps))
    except (ValueError, OSError) as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main()
