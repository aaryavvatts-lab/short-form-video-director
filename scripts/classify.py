"""Derive capabilities from a skill's name, its own description and its inventory category."""
import re

CATEGORY_STAGES = {1: ["animation", "editing"], 2: ["animation"], 3: ["animation", "assets"], 4: ["animation"],
                   5: ["animation"], 6: ["hook", "script"], 7: ["research"], 8: ["script"], 9: ["storyboard"],
                   10: ["direction"], 11: ["voiceover"], 12: ["captions"], 13: ["editing"], 14: ["sound"],
                   15: ["editing"], 16: ["editing"], 17: ["render"], 18: ["assets"], 0: []}
STAGE_WORDS = {
    "research": r"research|trend|outlier|competitor|niche|ideation|topic ideas?|find what to make",
    "hook": r"\bhooks?\b|first three seconds|opening line",
    "script": r"script(writing)?\b|narration script|screenplay|story craft",
    "direction": r"direct(or|ion)\b|art direction|creative direction|visual identity",
    "voiceover": r"text[- ]to[- ]speech|voice[- ]?overs?\b|narrat(e|ion) audio|\btts\b",
    "storyboard": r"storyboard|shot[- ]list|shot plan",
    "assets": r"character (design|sheet)|3d model|texture|illustrat|image generation|assets?\b",
    "animation": r"animat|motion graphic|render(s|ed)? (to )?mp4|kinetic",
    "editing": r"\bedit(ing|or)?\b|trim|cuts?\b|compositing",
    "captions": r"caption|subtitle|transcri",
    "sound": r"sound (effects?|design)|\bsfx\b|soundtrack|audio mix",
    "render": r"ffmpeg|encode|export|render",
    "qc": r"video (check|qa|review)|review (a|the) (finished )?video|check a finished video|video debug",
}
STYLE_WORDS = {
    "cartoon-2d": r"cartoon|2d\b|hand[- ]drawn|doodle",
    "stickman": r"stick[- ]?(man|figure)",
    "3d": r"\b3d\b|three\.?js|blender|roblox",
    "cinematic-3d": r"cinematic.{0,40}\b3d\b|photo-?real",
    "character": r"character animat|character design",
    "low-poly": r"low[- ]?poly|ps1",
    "motion-graphics": r"motion graphic|infographic|motion design",
    "typography": r"kinetic|typograph",
    "explainer": r"explainer|educat|explain",
    "science": r"scien|diagram|data visuali",
    "math": r"manim|\bmath|equation|3blue1brown",
    "documentary": r"documentar|archival|history",
    "story": r"story|narrative",
    "faceless": r"faceless",
    "mixed-media": r"collage|mixed[- ]media|paper[- ]cut",
}
NARROW = {"product": r"\b(product|saas|launch|brand|ads?\b|advert|commercial|e-?commerce|promo|real[- ]estate|contractor|business)",
          "talking-head": r"talking[- ]head|footage|podcast|long[- ]form|webinar"}
END_TO_END = r"(from (an |a )?(one[- ]line )?idea|idea to (finished |upload-ready )?(mp4|video)|finished .{0,20}video)"
ENGINES = {"hyperframes": r"hyperframes", "remotion": r"remotion", "blender": r"blender", "manim": r"manim",
           "after-effects": r"after effects", "three": r"three\.?js"}


def category_of(name, description):
    """For installed skills outside the catalog: no category, stages come from the description."""
    return 0


def requirements(name, category, description):
    d = description.lower()
    need = set()
    if (re.match(r"^(three-d-|procedural-blender|blender-|start-blender)", name) or re.search(r"\bblender\b", d)
            and not re.search(r"or (three|hyperframes|remotion)", d)):
        need.add("blender")
    if category == 3 and not re.match(r"^(threejs-|lowpoly-|low-poly)", name) and "three.js" not in d:
        need.add("blender")
    if name in ("premiere-bridge", "premiere-connector", "pr-cut", "premiere-sfx-design", "openedit-premiere-computer-use"):
        need.add("premiere")
    if (name.startswith("ae-") or name in ("after-effects-aedev", "after-effects-scripting", "run-ae-motion",
                                           "automating-after-effects-from-code")):
        need.add("after_effects")
    if name == "openedit-resolve-computer-use":
        need.add("resolve")
    if name.startswith("manim") or name == "video-course":
        need.add("manim")
    if name.startswith("fal-") or name == "genmedia":
        need.add("FAL_KEY")
    if name.startswith("heygen-"):
        need.add("HEYGEN_API_KEY")
    if (name.startswith("architect-") or "elevenlabs" in d[:200] or name == "elevenlabs") and "fallback" not in d:
        need.add("ELEVENLABS_API_KEY")
    if name in ("tts", "characteristic-voice"):
        need.discard("ELEVENLABS_API_KEY")
    return sorted(need)


def classify(name, category, description):
    text = name.replace("-", " ") + ". " + description.lower()
    stages = list(CATEGORY_STAGES.get(category, []))
    hits = [s for s, p in STAGE_WORDS.items() if re.search(p, text)]
    named = [s for s, p in STAGE_WORDS.items() if re.search(p, name.replace("-", " "))]
    for s in named + hits:
        if s not in stages and (category == 0 or s in named or len(stages) < 3):
            stages.append(s)
    if named:  # what the name says it does outranks its inventory category
        stages.sort(key=lambda s: s not in named)
    engine = next((e for e, p in ENGINES.items() if re.search(p, text)), "")
    return {"stages": stages, "styles": [s for s, p in STYLE_WORDS.items() if re.search(p, text)],
            "narrow": [k for k, p in NARROW.items() if re.search(p, text)],
            "end_to_end": bool(re.search(END_TO_END, description.lower())), "engine": engine,
            "requires": requirements(name, category, description),
            "cost": "paid service" if any(k.isupper() for k in requirements(name, category, description)) else "local"}
