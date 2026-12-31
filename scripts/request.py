"""Turn a sentence into duration, topic, style and narration mode."""
import re

MIN_SECONDS, MAX_SECONDS = 5, 180
WORDS = dict(zip("one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(), range(1, 20)))
TENS = dict(zip("twenty thirty forty fifty sixty seventy eighty ninety".split(), range(20, 100, 10)))
UNIT = r"(seconds?|secs?|sec|s|minutes?|mins?|min|m)\b"
SILENT = r"\b((with )?no|without) (narration|voice[- ]?over)\b|\bsilent (video|reel|short|animation)\b"
FORMAT_NOUN = r"\s*(video|reel|short|clip|animation|explainer|cartoon|film|piece)\b"
# Order is precedence when a request names several looks.
STYLES = [("blender", r"\bblender\b"), ("stickman", r"stick[- ]?(man|figure)"),
          ("typography", r"kinetic|typograph"), ("low-poly", r"low[- ]?poly|ps1"), ("3d", r"\b3[- ]?d\b|three[- ]dimensional"),
          ("cartoon-2d", r"cartoon|\b2[- ]?d\b|hand[- ]drawn"), ("math", r"\bmanim\b|mathematical animation"),
          ("mixed-media", r"mixed[- ]media|collage"), ("documentary", r"documentary"),
          ("motion-graphics", r"motion[- ]graphics?|infographic"), ("science", r"scientific visuali[sz]ation"),
          ("explainer", r"explainer|educational"), ("faceless", r"faceless"), ("story", r"\bstory\b|storytelling")]


class RequestError(ValueError):
    pass


def numbers(text):
    """Spell-out numbers and fraction phrases as digits."""
    t = text.lower()
    t = re.sub(r"\b(a|one) and a half minutes?\b", "1.5 minutes", t)
    t = re.sub(r"\b(\w+) and a half minutes?\b", lambda m: "%s.5 minutes" % WORDS.get(m[1], m[1]), t)
    t = re.sub(r"\bhalf (a )?minute\b", "30 seconds", t)
    t = re.sub(r"\ba (minute|second)\b", r"1 \1", t)
    t = re.sub(r"\b(%s)[- ](%s)\b" % ("|".join(TENS), "|".join(list(WORDS)[:9])), lambda m: str(TENS[m[1]] + WORDS[m[2]]), t)
    return re.sub(r"\b(%s)\b" % "|".join(list(WORDS) + list(TENS)), lambda m: str({**WORDS, **TENS}[m[1]]), t)


def is_decade(text, m):
    """'the 1980s' and '90s music' name a period, not a length."""
    if m[2] != "s" or not m[1].isdigit():
        return False
    n = int(m[1])
    if re.match(FORMAT_NOUN, text[m.end():]):
        return n >= 1000
    return n >= 1000 or (n % 10 == 0 and n >= 50) or bool(re.search(r"(\bthe |')$", text[:m.start()]))


def duration(text):
    """(seconds or None, range or None). Raises RequestError for impossible lengths."""
    t = numbers(text)
    scale = lambda u: 60 if u.startswith("m") else 1
    combo = re.search(r"(?<![\w.-])(\d+)\s*(?:minutes?|mins?|m)\s*(?:and\s*)?(\d+)\s*(?:seconds?|secs?|s)\b", t)
    clock = re.search(r"\b(\d):([0-5]\d)\b", t)
    span = re.search(r"(?<![\w.])(\d+(?:\.\d+)?)\s*(?:-|to|–)\s*(\d+(?:\.\d+)?)\s*-?\s*" + UNIT, t)
    found = [m for m in re.finditer(r"(?<![\w.])(-?\d+(?:\.\d+)?)\s*-?\s*" + UNIT, t) if not is_decade(t, m)]
    found.sort(key=lambda m: m[2] in ("s", "m"))  # spelled-out units win
    one = found[0] if found else None
    bounds = None
    if combo:
        value = int(combo[1]) * 60 + int(combo[2])
    elif span:
        bounds = (float(span[1]) * scale(span[3]), float(span[2]) * scale(span[3]))
        if bounds[0] > bounds[1]:
            raise RequestError("the duration range is reversed")
        value = sum(bounds) / 2
    elif one:
        value = float(one[1]) * scale(one[2])
    elif clock:
        value = int(clock[1]) * 60 + int(clock[2])
    else:
        return None, None
    for v in bounds or (value,):
        if not MIN_SECONDS <= v <= MAX_SECONDS:
            raise RequestError("supported length is %d to %d seconds, got %g" % (MIN_SECONDS, MAX_SECONDS, v))
    return round(value, 1), bounds


def split(text):
    """(format part, topic). Style words inside the topic must not choose the style."""
    m = re.search(r"\b(about|explaining|explains|on how|on why|showing|covering|why|how|what would happen)\b", text, re.I)
    if not m:
        return text, text.strip()
    head, tail = text[:m.start()], text[m.start():]
    topic = re.sub(r"^(about|explaining|explains|on|showing|covering)\s+", "", tail, flags=re.I)
    # trailing modifiers such as "... in low poly" or "... with 3D visualizations" are style, not topic
    mod = re.search(r"\s+(in|as|using|with)\s+(an?\s+)?[\w -]{0,30}?(3[- ]?d|2[- ]?d|low[- ]?poly|cartoon|stick ?figure|kinetic|motion[- ]graphics?|blender|collage|documentary)\b[\w -]*[.!]?$", topic, re.I)
    if mod:
        head, topic = head + " " + topic[mod.start():], topic[:mod.start()]
    return head, topic.strip(" .!?")


def interpret(text, seconds=None, style=None):
    if seconds is None:
        seconds, bounds = duration(text)
    else:
        if not MIN_SECONDS <= seconds <= MAX_SECONDS:
            raise RequestError("supported length is %d to %d seconds" % (MIN_SECONDS, MAX_SECONDS))
        bounds = None
    head, topic = split(text)
    found = [s for s, p in STYLES if re.search(p, head, re.I)]
    if style:
        if style not in dict(STYLES):
            raise RequestError("unknown style %s; choose from %s" % (style, ", ".join(dict(STYLES))))
        found = [style] + [s for s in found if s != style]
    return {"topic": topic, "seconds": seconds, "range": bounds, "style": found[0] if found else "explainer",
            "also": found[1:], "cinematic": bool(re.search(r"cinematic", head, re.I)),
            "narrated": not (re.search(SILENT, head, re.I) or re.search("(" + SILENT + r")[ .!]*$", text, re.I))}
