"""Choose what draws the pictures. A different look is never substituted silently."""
import lib

# style -> (engine, fidelity) in order of preference.
# equivalent: same look. lower: recognisably the look, less quality. incompatible: a different look.
HTML = [("hyperframes", "equivalent"), ("remotion", "equivalent")]
CHOICES = {
    "cinematic-3d": [("blender", "equivalent"), ("three", "lower"), ("hyperframes", "incompatible")],
    "3d": [("blender", "equivalent"), ("three", "equivalent"), ("hyperframes", "incompatible")],
    "low-poly": [("three", "equivalent"), ("blender", "equivalent"), ("hyperframes", "incompatible")],
    "blender": [("blender", "equivalent"), ("three", "lower"), ("hyperframes", "incompatible")],
    "math": [("manim", "equivalent"), ("hyperframes", "lower"), ("remotion", "lower")],
    "cartoon-2d": HTML, "stickman": HTML, "character": HTML + [("blender", "equivalent")],
}


def present(env):
    node = lib.usable(env, "node")
    return {"hyperframes": bool(env.get("hyperframes")) and node and bool(env.get("chrome")),
            "remotion": bool(env.get("remotion")) and node, "blender": bool(env.get("blender")),
            "three": bool(env.get("three")) and node and bool(env.get("chrome")), "manim": bool(env.get("manim"))}


def choose(style, env, software=(), accepted=False):
    """{engine, fidelity, status: ready|needs_approval|blocked, message, pipeline}."""
    have = present(env)
    options = list(CHOICES.get(style, HTML))
    for name in software:  # software the owner named comes first
        if name in ("blender", "manim"):
            options = [(name, "equivalent")] + [o for o in options if o[0] != name]
    wanted = options[0][0]
    named = [s for s in software if s in ("blender", "manim")]
    pick = next(((e, f) for e, f in options if have.get(e) and f != "incompatible"), None)
    fallback = next(((e, f) for e, f in options if have.get(e)), None)
    out = {"wanted": wanted, "engine": None, "fidelity": None, "status": "blocked", "message": ""}
    if pick and (pick[0] == wanted or (pick[1] == "equivalent" and not named)):
        out.update(engine=pick[0], fidelity=pick[1], status="ready")
    elif pick:
        out.update(engine=pick[0], fidelity=pick[1], status="ready" if accepted else "needs_approval",
                   message="%s is not available. %s can give a %s-quality version. Ask before using it." % (wanted, pick[0], pick[1]))
    elif fallback:
        out.update(engine=fallback[0], fidelity="incompatible", status="ready" if accepted else "blocked",
                   message="This look needs %s. %s would be a different visual style, so production is blocked until you install it or accept the change." % (wanted, fallback[0]))
    else:
        out["message"] = "No animation runtime is installed. Installing one needs your approval."
    out["pipeline"] = [p for p in (out["engine"], "ffmpeg mastering") if p]
    return out
