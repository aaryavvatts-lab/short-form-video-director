#!/usr/bin/env python3
"""Score every registry skill for every stage and explain the choice. Same inputs, same plan."""
import argparse, json, re, sys
import lib, request
from stages import STAGES

# Skills read and judged dependable for a stage. A flat bonus: position carries no meaning.
REVIEWED = {
    "research": {"topics", "video-ideation", "remarkable-ideas", "yt-research", "trend-report", "content-ideas"},
    "hook": {"hooks", "virality-ootto", "viral-hooks-rediumvex", "social-video-hooks", "viral-reel-playbook"},
    "script": {"scriptwriting", "narration", "script-coach", "reel-script"},
    "direction": {"video-director", "cinematic-director", "color-script", "video-shotcraft", "character-consistency"},
    "voiceover": {"text-to-speech", "tts", "voice-direction", "create-audio"},
    "storyboard": {"storyboard-chefy3x", "storyboard", "shot-list", "scene-breakdown"},
    "assets": {"character-design", "character-consistency", "character-sheet"},
    "animation": {"hyperframes", "remotion-best-practices", "cartoon-shorts", "lowpoly-shorts", "short-animation-skill",
                  "story-animator", "stickman-shorts", "motion-doctrine", "threejs-impl-animation"},
    "editing": {"video-editing", "everything-video-editing", "cutting-rhythm"},
    "captions": {"remotion-captions", "captions-overlay", "captions", "transcribe"},
    "sound": {"procedural-sfx", "sound-design", "sound-design-salomonmuriel"},
    "render": {"ffmpeg-skill", "ffmpeg", "hyperframes-cli"},
    "qc": {"video-check", "review-loop", "export-checklist", "video-debug"},
}
RELATED = {"low-poly": {"3d"}, "3d": {"low-poly"}, "blender": {"3d"}, "stickman": {"cartoon-2d"},
           "science": {"explainer"}, "math": {"science", "explainer"}, "documentary": {"story"},
           "faceless": {"story"}, "story": {"faceless"}, "typography": {"motion-graphics"},
           "mixed-media": {"motion-graphics"}}
SPECIFIC_LOOKS = {"cartoon-2d", "stickman", "3d", "low-poly", "math", "typography"}
STOP = {"video", "make", "short", "animated", "animation", "second", "seconds", "about", "with", "that", "this", "what", "would", "happen", "create", "they", "does", "from"}


def engine_for(req, env):
    """(engine, warnings). Only engines whose runtime is actually present."""
    have = {"hyperframes": bool(env.get("hyperframes")) and lib.usable(env, "node") and bool(env.get("chrome")),
            "remotion": bool(env.get("remotion")) and lib.usable(env, "node"),
            "blender": bool(env.get("blender")), "manim": bool(env.get("manim"))}
    wanted = {"blender": ["blender", "hyperframes", "remotion"], "math": ["manim", "hyperframes", "remotion"]}.get(
        req["style"], ["hyperframes", "remotion"])
    warnings = []
    pick = next((e for e in wanted if have[e]), None)
    if wanted[0] in ("blender", "manim") and not have[wanted[0]]:
        warnings.append("%s is not available; using %s. Say if you want it installed." % (wanted[0].capitalize(), pick or "nothing"))
    if not pick:
        warnings.append("No animation runtime found locally. Installing HyperFrames or Remotion needs your approval.")
    return pick, warnings


def score(r, stage, req, engine, words):
    reasons, total = [], 0.0
    def add(n, why):
        nonlocal total
        total += n
        reasons.append("%+g %s" % (n, why))
    reviewed = r["name"] in REVIEWED.get(stage, ())
    first = reviewed or r["stages"][0] == stage
    add(5 if first else 1, "stage fit" if first else "secondary stage")
    if reviewed:
        add(6, "reviewed for this stage")
    if r.get("origin") == "discovered":
        add(-4, "not in the reviewed catalog")
    if engine and r["name"] == engine and stage == "animation":
        add(3, "is the chosen engine")
    wanted = {req["style"]} | set(req["also"])
    related = set().union(*[RELATED.get(s, set()) for s in wanted])
    if stage in ("animation", "assets", "direction", "storyboard"):
        hit, near = wanted & set(r["styles"]), related & set(r["styles"])
        looks = set(r["styles"]) & SPECIFIC_LOOKS
        if looks and not looks & (wanted | related):
            add(-7, "built for another look")
        elif hit:
            add(4, "style " + ",".join(sorted(hit)))
        elif near:
            add(2, "related style")
    if r.get("engine") and engine and stage in ("animation", "captions", "render", "editing", "direction"):
        if r["engine"] == engine or (r["engine"] == "three" and req["style"] in ("3d", "low-poly")):
            add(3, "matches engine " + engine)
        else:
            add(-6, "tied to " + r["engine"])
    name_words = set(r["name"].split("-"))
    text_words = set(re.findall(r"[a-z]{4,}", r.get("purpose", "").lower()))
    if words & name_words:
        add(2, "name matches topic")
    elif words & text_words:
        add(min(len(words & text_words), 2) * 0.5, "description mentions topic")
    if r.get("narrow") and not set(r["narrow"]) & set(re.findall(r"product|talking-head", req["topic"].lower())):
        add(-5, "specialised for " + "/".join(r["narrow"]))
    if r.get("end_to_end") and stage != "animation":
        add(-4, "tries to make the whole video")
    if r.get("cost") == "paid service":
        add(-3, "paid service")
    return total, reasons


def plan(text, seconds=None, style=None, env=None, records=None):
    env = env or lib.environment()
    if records is None:
        import discover_skills
        records = discover_skills.build(env)
    req = request.interpret(text, seconds, style)
    engine, warnings = engine_for(req, env)
    words = set(re.findall(r"[a-z]{4,}", req["topic"].lower())) - STOP
    out = {"request": req, "engine": engine, "warnings": warnings, "questions": [], "stages": {},
           "timing_model": "narration audio" if req["narrated"] else "beat timing, no narration"}
    if req["seconds"] is None:
        out["questions"].append("How long should the video be, in seconds?")
    if req["also"]:
        warnings.append("Several looks named; leading with %s, adding %s where it helps." % (req["style"], ", ".join(req["also"])))
    for stage_id, (title, needs, outputs, capability, _) in STAGES.items():
        if capability is None or (capability == "voiceover" and not req["narrated"]):
            continue
        ranked, rejected = [], []
        for r in records:
            if capability not in r["stages"] and r["name"] not in REVIEWED.get(capability, ()):
                continue
            value, reasons = score(r, capability, req, engine, words)
            if r["status"] in lib.USABLE and value <= 0:
                rejected.append((value, r["name"], "not relevant enough: " + "; ".join(reasons)))
            elif r["status"] in lib.USABLE:
                ranked.append((value, r["name"], reasons, r))
            else:
                rejected.append((value, r["name"], "%s: %s" % (r["status"], r["status_reason"])))
        ranked.sort(key=lambda x: (-x[0], x[1]))
        rejected.sort(key=lambda x: (-x[0], x[1]))
        best = ranked[0] if ranked and ranked[0][0] > 0 else None
        support = [x for x in ranked[1:3] if best and x[0] >= best[0] - 6 and x[0] > 5]
        rest = [x for x in ranked[1:] if x not in support and x[0] > 2]
        out["stages"][stage_id] = {
            "primary": best and best[1], "supporting": [x[1] for x in support], "fallback": [x[1] for x in rest[:2]],
            "why": best[2] if best else ["no usable skill; do this stage directly"],
            "availability": best[3]["status"] if best else "none",
            "requires": best[3].get("requires", []) if best else [],
            "inputs": [o for u in needs for o in STAGES[u][2]], "outputs": outputs,
            "rejected": [{"name": n, "why": w} for _, n, w in rejected[:3]]
            + [{"name": x[1], "why": "scored %g, lower than the chosen skill" % x[0]} for x in rest[2:4]],
        }
    v = out["stages"].get("voiceover")
    if v and not env.get("ELEVENLABS_API_KEY"):
        v["local_fallback"] = "local neural voice if its model is cached, else system voice (say)" if env.get("say") else "local neural voice if cached, else ask for a recording"
    if not env.get("ffmpeg"):
        warnings.append("ffmpeg is missing; rendering and checks cannot run.")
    return out


def main():
    a = argparse.ArgumentParser()
    a.add_argument("request")
    a.add_argument("--seconds", type=float)
    a.add_argument("--style")
    a.add_argument("--brief", action="store_true", help="one line per stage")
    args = a.parse_args()
    try:
        p = plan(args.request, args.seconds, args.style)
    except request.RequestError as e:
        sys.exit("Cannot use this request: %s" % e)
    if args.brief:
        print(json.dumps(p["request"]), "| engine", p["engine"])
        for k, s in p["stages"].items():
            print("%-18s %s  + %s  / %s" % (k, s["primary"], ",".join(s["supporting"]), ",".join(s["fallback"])))
        for w in p["warnings"] + p["questions"]:
            print("!", w)
    else:
        print(json.dumps(p, indent=1))


if __name__ == "__main__":
    main()
