#!/usr/bin/env python3
"""Project state: checkpoints, staleness, retries. Writes are atomic and locked.

  project.py status|next <dir>
  project.py start|complete|fail|block|skip <dir> <stage> [--reason text]
  project.py allow-freeze <dir> --reason text
  project.py scenes <dir>          list animation scenes that still need rendering
"""
import argparse, contextlib, hashlib, json, os, sys, tempfile, time, uuid
from pathlib import Path
from stages import STAGES, SKIPPABLE, RETRIES

try:
    import fcntl
except ImportError:  # no file locking on this system
    fcntl = None

DONE = ("completed", "skipped")


class StateError(ValueError):
    pass


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def write_json(path, data):
    path = Path(path)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-")
    with os.fdopen(fd, "w") as f:
        json.dump(data, f, indent=1)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def load(folder):
    try:
        return json.loads((Path(folder) / "project.json").read_text())
    except (OSError, ValueError) as e:
        raise StateError("cannot read project.json: %s" % e)


@contextlib.contextmanager
def locked(folder):
    with open(Path(folder) / ".lock", "w") as f:
        if fcntl:
            fcntl.flock(f, fcntl.LOCK_EX)
        yield


def new_state(topic, seconds, **extra):
    state = {"id": uuid.uuid4().hex[:8], "topic": topic, "duration_s": seconds, "platform": "vertical",
             "fps": 30, "narrated": True, "created": time.strftime("%Y-%m-%d %H:%M:%S"), "stages": {}}
    state.update(extra)
    state["stages"] = {s: {"status": "pending", "attempts": 0} for s in STAGES}
    return state


def outputs(stage, state):
    files = list(STAGES[stage][2])
    if stage == "voiceover" and not state.get("narrated", True):
        files = [f for f in files if not f.endswith(".wav")]
    if stage == "request":
        files = []  # project.json changes on every checkpoint, so it is not hashed
    return files


# manifest of a stage -> the files it points to
REFERENCES = {
    "assets": ("06-assets/asset-manifest.json", lambda d: [x["file"] for x in d["assets"]]),
    "animation": ("07-animation/animation-timeline.json",
                  lambda d: [d["composition"]] + [s[k] for s in d["scenes"] for k in ("file", "source") if s.get(k)]),
    "editing": ("08-editing/edit-decision-list.json", lambda d: [d["output"]] + [c["file"] for c in d["clips"]]),
    "sound": ("09-sound-design/sound-cues.json", lambda d: [c["file"] for c in d["cues"]]),
}


def referenced(folder, stage):
    if stage not in REFERENCES:
        return []
    manifest, files = REFERENCES[stage]
    try:
        return sorted({str(f) for f in files(json.loads((Path(folder) / manifest).read_text()))})
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return []


def current_hashes(folder, stage, state):
    """The stage's own files and every file they point to."""
    files = outputs(stage, state) + referenced(folder, stage)
    return {f: digest(Path(folder) / f) if (Path(folder) / f).is_file() else None for f in files}


def refresh(folder, state):
    """Mark completed stages stale when their files or anything upstream changed."""
    for stage, spec in STAGES.items():  # declared in dependency order
        rec = state["stages"][stage]
        if rec["status"] not in DONE:
            continue
        why = None
        if rec["status"] == "completed" and current_hashes(folder, stage, state) != rec.get("hashes", {}):
            why = "its files changed or disappeared"
        for up in spec[1]:
            u = state["stages"][up]
            if u["status"] not in DONE:
                why = why or "upstream %s is %s" % (up, u["status"])
            elif rec.get("inputs", {}).get(up) != u.get("hashes", {}):
                why = why or "upstream %s changed" % up
        if why:
            rec.update(status="stale", reason=why)
    return state


def ready(state):
    """Stages that can be worked on now. Independent ones may run in parallel."""
    return [s for s, spec in STAGES.items() if state["stages"][s]["status"] not in DONE + ("blocked",)
            and all(state["stages"][u]["status"] in DONE for u in spec[1])]


def summary(folder):
    with locked(folder):
        state = refresh(folder, load(folder))
        write_json(Path(folder) / "project.json", state)
    by = {}
    for s, r in state["stages"].items():
        by.setdefault(r["status"], []).append(s)
    todo = ready(state)
    return {"id": state["id"], "by_status": by, "ready": todo, "next": todo[0] if todo else None,
            "finished": all(r["status"] in DONE for r in state["stages"].values()),
            "reasons": {s: r["reason"] for s, r in state["stages"].items() if r.get("reason")}}


def set_stage(folder, stage, action, reason=""):
    if stage not in STAGES:
        raise StateError("unknown stage %s; stages: %s" % (stage, ", ".join(STAGES)))
    import validate_project
    with locked(folder):
        state = refresh(folder, load(folder))
        rec = state["stages"][stage]
        waiting = [u for u in STAGES[stage][1] if state["stages"][u]["status"] not in DONE]
        if action in ("start", "complete", "skip") and waiting:
            raise StateError("%s needs %s first" % (stage, ", ".join(waiting)))
        if action == "complete":
            errors = validate_project.check(Path(folder), stage, state)
            if errors:
                rec.update(status="failed", reason="; ".join(errors), attempts=rec["attempts"] + 1)
                if rec["attempts"] >= RETRIES:
                    rec["status"] = "blocked"
                write_json(Path(folder) / "project.json", state)
                raise StateError("%s not accepted: %s" % (stage, "; ".join(errors)))
            rec.update(status="completed", reason="", attempts=0, hashes=current_hashes(folder, stage, state),
                       inputs={u: state["stages"][u].get("hashes", {}) for u in STAGES[stage][1]})
        elif action == "skip":
            if stage not in SKIPPABLE or not reason:
                raise StateError("only %s can be skipped, with a reason" % ", ".join(sorted(SKIPPABLE)))
            rec.update(status="skipped", reason=reason, hashes={},
                       inputs={u: state["stages"][u].get("hashes", {}) for u in STAGES[stage][1]})
        elif action == "start":
            rec.update(status="running", reason="")
        elif action == "fail":
            rec.update(status="failed", reason=reason, attempts=rec["attempts"] + 1)
            if rec["attempts"] >= RETRIES:
                rec["status"] = "blocked"
        elif action == "block":
            rec.update(status="blocked", reason=reason or "blocked")
        elif action == "reset":
            rec.update(status="pending", reason="", attempts=0)
        state = refresh(folder, state)
        write_json(Path(folder) / "project.json", state)
    return state["stages"][stage]["status"]


def allow_freeze(folder, reason):
    """Record an intentional still passage, so the export and render gate accept it."""
    if not reason.strip():
        raise StateError("say why the picture is meant to hold still")
    with locked(folder):
        state = load(folder)
        state.update(allow_freeze=True, freeze_reason=reason)
        write_json(Path(folder) / "project.json", state)


def scenes_to_render(folder):
    """Scenes whose render is missing or whose source changed since it was rendered."""
    folder = Path(folder)
    plan = json.loads((folder / "07-animation" / "animation-timeline.json").read_text())
    out = []
    for s in plan.get("scenes", []):
        render, source = folder / s.get("file", ""), folder / s.get("source", "")
        changed = s.get("source") and source.is_file() and s.get("source_sha256") != digest(source)
        if not render.is_file() or changed:
            out.append(s["scene"])
    return out


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("action", choices=["status", "next", "start", "complete", "fail", "block", "skip", "reset", "scenes", "allow-freeze"])
    a.add_argument("folder")
    a.add_argument("stage", nargs="?")
    a.add_argument("--reason", default="")
    x = a.parse_args()
    try:
        if x.action == "status":
            print(json.dumps(summary(x.folder), indent=1))
        elif x.action == "next":
            print(summary(x.folder)["next"])
        elif x.action == "allow-freeze":
            allow_freeze(x.folder, x.reason)
            print("recorded")
        elif x.action == "scenes":
            print(json.dumps(scenes_to_render(x.folder)))
        else:
            print(x.stage, set_stage(x.folder, x.stage, x.action, x.reason))
    except (StateError, OSError, ValueError) as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main()
