#!/usr/bin/env python3
"""Project state: fingerprinted settings, checkpoints, staleness, retries. Writes are atomic and locked.

  project.py status|next <dir>
  project.py start|complete|fail|block|reset <dir> <stage> [--reason text]
  project.py redo <dir> <stage> --reason text    reopen a stage (revisions); later stages become stale
  project.py keep <dir> <stage> --reason text    a changed setting does not affect this stage's files
  project.py set <dir> key=value ...             change production settings, e.g. resolution=4k captions=srt
  project.py allow-freeze <dir> --reason text    accept an intentional still passage
  project.py accept-engine <dir> --reason text   owner accepts a fallback look
  project.py used <dir> <stage> <skill>          record a skill that was actually loaded and applied
  project.py scenes <dir>                        animation scenes that still need rendering
  project.py scene-done <dir> <number>           record a finished scene render
"""
import argparse, contextlib, hashlib, json, os, re, sys, tempfile, time, uuid
from pathlib import Path
import request
from stages import STAGES, RETRIES, not_applicable

try:
    import fcntl
except ImportError:
    fcntl = None

DONE = ("completed", "skipped")
CONFIG = ("topic", "duration_s", "style", "engine", "width", "height", "fps", "audio_mode", "captions", "caption_scale",
          "language", "audience", "platform", "voice", "factual", "instructions", "allow_freeze", "allow_upscale")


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
        json.dump(data, f, indent=1, allow_nan=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def load(folder):
    try:
        state = json.loads((Path(folder) / "project.json").read_text())
        state["stages"], state["duration_s"]
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise StateError("cannot read project.json: %s" % e)
    # projects made by an earlier version
    narrated = state.get("narrated", True)
    for key, value in (("audio_mode", "narrated" if narrated else "music"), ("captions", "burned" if narrated else "none"),
                       ("width", 1080), ("height", 1920), ("fps", 30)):
        state.setdefault(key, value)
    for stage in STAGES:
        state["stages"].setdefault(stage, {"status": "pending", "attempts": 0})
    return state


@contextlib.contextmanager
def locked(folder):
    if not fcntl:
        raise StateError("file locking is unavailable; macOS or Linux is required")
    if not Path(folder).is_dir():
        raise StateError("no such project folder: %s" % folder)
    with open(Path(folder) / ".lock", "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def new_state(req, engine=None):
    state = {"id": uuid.uuid4().hex[:8], "created": time.strftime("%Y-%m-%d %H:%M:%S"), "request": req,
             "duration_s": req["seconds"], "engine": engine, "caption_scale": 1.0, "allow_freeze": False,
             "allow_upscale": False, "skills_used": {}}
    for key in ("topic", "style", "width", "height", "fps", "audio_mode", "captions", "language", "audience",
                "platform", "voice", "factual", "instructions"):
        state[key] = req[key]
    state["stages"] = {s: {"status": "pending", "attempts": 0} for s in STAGES}
    return state


def settings(state, stage):
    keys = CONFIG if stage == "request" else STAGES[stage][4]
    return {k: state.get(k) for k in keys}


def safe(folder, name):
    """Path of a project file, or None when it points outside the project."""
    root = Path(folder).resolve()
    p = (root / str(name)).resolve()
    return p if root in p.parents else None


def export_record(folder, state):
    """What an export is made from: the files and the settings."""
    files = []
    try:
        files.append(json.loads((Path(folder) / "08-editing/edit-decision-list.json").read_text())["output"])
    except (OSError, ValueError, KeyError, TypeError):
        pass
    if state.get("audio_mode") != "silent":
        files.append("09-sound-design/mix.wav")
    if state.get("captions") == "burned":
        files += ["10-captions/captions.srt", "04-voiceover/word-timestamps.json"]
    out = {}
    for name in files:
        p = safe(folder, name)
        out[name] = digest(p) if p and p.is_file() else None
    out["settings"] = {k: state.get(k) for k in STAGES["render"][4]}
    return out


def outputs(stage, state):
    files = list(STAGES[stage][2])
    if stage == "delivery" and state.get("captions") != "none":
        files.append("13-final/captions.srt")
    if stage == "voiceover" and state.get("audio_mode") != "narrated":
        files = [f for f in files if not f.endswith(".wav")]
    return files


LINKS = {".html": r"""(?:src|href)\s*=\s*["']([^"'#?]+)|url\(\s*["']?([^"')#?]+)""",
         ".js": r"""(?:\bfrom\s*|\bimport\s*\(?\s*|\brequire\s*\(\s*|\bfetch\s*\(\s*|new URL\(\s*)["']([^"'#?]+)""",
         ".py": r"""^\s*(?:from|import)\s+([\w.]+)"""}
LINKS.update({".htm": LINKS[".html"], ".css": LINKS[".html"], ".mjs": LINKS[".js"], ".jsx": LINKS[".js"],
              ".ts": LINKS[".js"], ".tsx": LINKS[".js"]})


def dependencies(folder, name, seen=None):
    """Local files a composition loads or imports, followed through HTML, CSS, scripts and Python."""
    seen = set() if seen is None else seen
    path = safe(folder, name)
    if not path or path.suffix.lower() not in LINKS or not path.is_file():
        return seen
    text = path.read_text(errors="ignore")
    python = path.suffix.lower() == ".py"
    for ref in re.findall(LINKS[path.suffix.lower()], text, re.M):
        ref = (ref if isinstance(ref, str) else ref[0] or ref[1]).strip()
        if python:
            ref = ref.replace(".", "/") + ".py"
        elif ref and path.suffix.lower() in (".js", ".mjs", ".jsx", ".ts", ".tsx") and not Path(ref).suffix:
            ref = next((ref + e for e in (".js", ".ts", ".jsx", ".tsx", ".mjs") if (path.parent / (ref + e)).is_file()), ref)
        if not ref or re.match(r"[a-z]+:|//", ref, re.I):
            continue
        target = (path.parent / ref).resolve()
        root = Path(folder).resolve()
        if root in target.parents and target.is_file():
            rel = str(target.relative_to(root))
            if rel not in seen:
                seen.add(rel)
                dependencies(folder, rel, seen)
    return seen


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
        found = {str(f) for f in files(json.loads((Path(folder) / manifest).read_text()))}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return []
    for name in list(found):
        found |= dependencies(folder, name)
    return sorted(found)


def current_hashes(folder, stage, state):
    """The stage's own files and every file they point to. None marks missing or outside the project."""
    out = {}
    for name in outputs(stage, state) + referenced(folder, stage):
        p = safe(folder, name)
        out[name] = digest(p) if p and p.is_file() else None
    if stage == "request":
        out["settings"] = hashlib.sha256(json.dumps(settings(state, stage), sort_keys=True).encode()).hexdigest()
    return out


def refresh(folder, state):
    """Mark completed stages stale when their files, settings or anything upstream changed."""
    skip = not_applicable(state)
    for stage, spec in STAGES.items():  # declared in dependency order
        rec = state["stages"][stage]
        if stage in skip:
            if rec["status"] != "skipped":
                rec.update(status="skipped", reason=skip[stage])  # keeps what it was made from
            continue
        if rec["status"] == "skipped":
            rec.update(status="pending", reason="")
        if rec["status"] != "completed":
            continue
        why = None
        if stage != "request" and current_hashes(folder, stage, state) != rec.get("hashes", {}):
            why = "its files changed or disappeared"
        changed = [k for k, v in settings(state, stage).items() if stage != "request" and k in rec.get("config", {}) and rec["config"][k] != v]
        if changed:
            why = why or "setting changed: " + ", ".join(changed)
        for up in spec[1]:
            u = state["stages"][up]
            if up == "request":
                continue  # its effect on a stage is exactly the settings that stage lists
            if u["status"] not in DONE:
                why = why or "upstream %s is %s" % (up, u["status"])
            elif rec.get("inputs", {}).get(up) != u.get("hashes", {}):
                why = why or "upstream %s changed" % up
        if why:
            rec.update(status="stale", reason=why)
    state["stages"]["request"]["hashes"] = current_hashes(folder, "request", state)
    return state


def ready(state):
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
            "reasons": {s: r["reason"] for s, r in state["stages"].items() if r.get("reason")},
            "skills_used": state.get("skills_used", {})}


def set_stage(folder, stage, action, reason=""):
    if stage not in STAGES:
        raise StateError("unknown stage %s; stages: %s" % (stage, ", ".join(STAGES)))
    import validate_project
    with locked(folder):
        state = refresh(folder, load(folder))
        rec = state["stages"][stage]
        if rec["status"] == "skipped":
            raise StateError("%s does not apply: %s" % (stage, rec["reason"]))
        waiting = [u for u in STAGES[stage][1] if state["stages"][u]["status"] not in DONE]
        if action in ("start", "complete") and waiting:
            raise StateError("%s needs %s first" % (stage, ", ".join(waiting)))
        if action == "complete":
            before = current_hashes(folder, stage, state)
            changed = [k for k, v in settings(state, stage).items() if k in rec.get("config", {}) and rec["config"][k] != v]
            old = rec.get("previous") or rec.get("hashes")
            unchanged = stage not in ("request", "render") and old == before and rec.get("kept") != settings(state, stage)
            if unchanged and (changed or rec.get("previous")):
                raise StateError("%s: %s, but its files are the same. Update them, or `keep` with the reason they still fit."
                                 % (stage, "changed " + ", ".join(changed) if changed else "a revision was asked for"))
            errors = validate_project.check(Path(folder), stage, state)
            if current_hashes(folder, stage, state) != before:
                errors = errors or ["files changed while they were being checked"]
            if errors:
                rec.update(status="failed", reason="; ".join(errors), attempts=rec["attempts"] + 1)
                if rec["attempts"] >= RETRIES:
                    rec["status"] = "blocked"
                write_json(Path(folder) / "project.json", state)
                raise StateError("%s not accepted: %s" % (stage, "; ".join(errors)))
            rec.update(status="completed", reason="", attempts=0, hashes=before, config=settings(state, stage),
                       inputs={u: state["stages"][u].get("hashes", {}) for u in STAGES[stage][1]})
            rec.pop("previous", None)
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
        elif action == "redo":
            if not reason.strip():
                raise StateError("say what is being revised")
            rec.update(status="stale", reason="revision: " + reason, attempts=0, previous=rec.get("hashes") or rec.get("previous"), hashes={})
            rec.pop("kept", None)
        elif action == "keep":
            if not reason.strip():
                raise StateError("say why the files still fit")
            rec.update(kept=settings(state, stage), kept_reason=reason)
            rec.pop("previous", None)
        else:
            raise StateError("unknown action " + action)
        state = refresh(folder, state)
        write_json(Path(folder) / "project.json", state)
    return state["stages"][stage]["status"]


def change(folder, assignments):
    """Change production settings. Only the stages that depend on them become stale."""
    with locked(folder):
        state = load(folder)
        for item in assignments:
            key, _, value = item.partition("=")
            if key == "resolution":
                if value.lower() not in request.RESOLUTIONS:
                    raise StateError("resolution must be one of " + ", ".join(request.RESOLUTIONS))
                state["width"], state["height"] = request.RESOLUTIONS[value.lower()]
                continue
            choices = {"fps": [str(x) for x in request.FPS], "captions": request.CAPTIONS, "audio_mode": request.AUDIO,
                       "style": request.STYLE_NAMES, "allow_upscale": ("yes", "no"), "factual": ("yes", "no")}
            if key in choices and value not in choices[key]:
                raise StateError("%s must be one of %s" % (key, ", ".join(choices[key])))
            if key == "fps":
                value = int(value)
            elif key in ("allow_upscale", "factual"):
                value = value == "yes"
            elif key in ("duration_s", "caption_scale"):
                try:
                    value = float(value)
                except ValueError:
                    raise StateError(key + " must be a number")
                low, high = (request.MIN_SECONDS, request.MAX_SECONDS) if key == "duration_s" else (0.6, 1.8)
                if not low <= value <= high:
                    raise StateError("%s must be %s to %s" % (key, low, high))
            elif key not in ("topic", "style", "captions", "audio_mode", "language", "audience", "platform", "voice", "engine", "instructions"):
                raise StateError("unknown setting " + key)
            state[key] = value
        state = refresh(folder, state)
        write_json(Path(folder) / "project.json", state)


def mutate(folder, fn):
    with locked(folder):
        state = load(folder)
        fn(state)
        write_json(Path(folder) / "project.json", refresh(folder, state))


def allow_freeze(folder, reason):
    if not reason.strip():
        raise StateError("say why the picture is meant to hold still")
    mutate(folder, lambda s: s.update(allow_freeze=True, freeze_reason=reason))


def accept_engine(folder, reason):
    if not reason.strip():
        raise StateError("record what the owner agreed to")
    mutate(folder, lambda s: s.update(engine_accepted=reason))


def record_skill(folder, stage, skill):
    def add(s):
        if stage not in STAGES:
            raise StateError("unknown stage " + stage)
        used = s.setdefault("skills_used", {}).setdefault(stage, [])
        if skill not in used:
            used.append(skill)
    mutate(folder, add)


def scene_key(folder, state, scene, composition):
    """Everything that decides what a scene looks like."""
    names = {composition, scene.get("source") or composition}
    for n in list(names):
        names |= dependencies(folder, n)
    files = {}
    for n in sorted(names):
        p = safe(folder, n)
        files[n] = digest(p) if p and p.is_file() else None
    data = [files, {k: state.get(k) for k in ("width", "height", "fps", "engine", "style")},
            {k: v for k, v in scene.items() if k != "source_sha256"}]
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def _scenes(folder):
    plan = json.loads((Path(folder) / "07-animation" / "animation-timeline.json").read_text())
    try:
        cache = json.loads((Path(folder) / "07-animation" / "scene-cache.json").read_text())
    except (OSError, ValueError):
        cache = {}
    return plan, cache


def scenes_to_render(folder):
    state = load(folder)
    plan, cache = _scenes(folder)
    out = []
    for s in plan.get("scenes", []):
        render = safe(folder, s.get("file", ""))
        known = cache.get(str(s["scene"]))
        if (not render or not render.is_file() or not known or known["key"] != scene_key(folder, state, s, plan["composition"])
                or known["render"] != digest(render)):
            out.append(s["scene"])
    return out


def scene_done(folder, number):
    with locked(folder):
        state = load(folder)
        plan, cache = _scenes(folder)
        scene = next((s for s in plan.get("scenes", []) if s["scene"] == number), None)
        render = scene and safe(folder, scene.get("file", ""))
        if not render or not render.is_file():
            raise StateError("scene %s has no render" % number)
        cache[str(number)] = {"key": scene_key(folder, state, scene, plan["composition"]), "render": digest(render)}
        write_json(Path(folder) / "07-animation" / "scene-cache.json", cache)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("action", choices=["status", "next", "start", "complete", "fail", "block", "reset", "redo", "keep", "set",
                                      "allow-freeze", "accept-engine", "used", "scenes", "scene-done"])
    a.add_argument("folder")
    a.add_argument("args", nargs="*")
    a.add_argument("--reason", default="")
    x = a.parse_args()
    try:
        if x.action == "status":
            print(json.dumps(summary(x.folder), indent=1))
        elif x.action == "next":
            print(summary(x.folder)["next"])
        elif x.action == "scenes":
            print(json.dumps(scenes_to_render(x.folder)))
        elif x.action == "scene-done":
            scene_done(x.folder, int(x.args[0]))
            print("recorded")
        elif x.action == "set":
            change(x.folder, x.args)
            print(json.dumps(summary(x.folder)["reasons"], indent=1))
        elif x.action == "allow-freeze":
            allow_freeze(x.folder, x.reason)
        elif x.action == "accept-engine":
            accept_engine(x.folder, x.reason)
        elif x.action == "used":
            record_skill(x.folder, x.args[0], x.args[1])
        else:
            stage = x.args[0] if x.args else ""
            print(stage, set_stage(x.folder, stage, x.action, x.reason))
    except (StateError, OSError, ValueError, KeyError, IndexError) as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main()
