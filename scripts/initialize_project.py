#!/usr/bin/env python3
"""Create a project from the owner's request. Every requirement in it is kept. Prints the folder."""
import argparse, re, sys
from pathlib import Path
import engines, lib, project, request
from stages import FOLDERS


def create(text, seconds=None, root="projects", style=None, env=None):
    req = request.interpret(text, seconds, style)
    if not req["topic"].strip():
        raise request.RequestError("no topic")
    if req["seconds"] is None:
        raise request.RequestError("how long should the video be?")
    if req["conflicts"]:
        raise request.RequestError("please settle: " + "; ".join(req["conflicts"]))
    engine = engines.choose(req["style"], env or lib.environment(), req["software"])
    state = project.new_state(req, engine["engine"])
    name = re.sub(r"[^a-z0-9]+", "-", req["topic"].lower()).strip("-")[:40] or "video"
    folder = Path(root) / ("%s-%s" % (name, state["id"]))
    folder.mkdir(parents=True)
    for f in FOLDERS:
        (folder / f).mkdir()
    project.write_json(folder / "project.json", state)
    project.set_stage(folder, "request", "complete")
    if engine["status"] != "ready":
        project.set_stage(folder, "animation", "block", engine["message"])
    return folder


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("request", help="the owner's words, unchanged")
    a.add_argument("--seconds", type=float)
    a.add_argument("--root", default="projects")
    a.add_argument("--style", choices=request.STYLE_NAMES)
    x = a.parse_args()
    try:
        print(create(x.request, x.seconds, x.root, x.style))
    except (ValueError, OSError) as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main()
