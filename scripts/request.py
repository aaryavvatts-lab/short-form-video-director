"""Turn a sentence, or "Key: value" lines, into production requirements. Nothing the owner said is dropped."""
import re

MIN_SECONDS, MAX_SECONDS = 5, 180
WORDS = dict(zip("one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(), range(1, 20)))
TENS = dict(zip("twenty thirty forty fifty sixty seventy eighty ninety".split(), range(20, 100, 10)))
UNIT = r"(seconds?|secs?|sec|s|minutes?|mins?|min|m)\b"
FORMAT_NOUN = r"\s*(video|reel|short|clip|animation|explainer|cartoon|film|piece|story)\b"
# Order is precedence when a request names several looks.
STYLES = [("blender", r"\bblender\b"), ("stickman", r"stick[- ]?(man|figure)"),
          ("typography", r"kinetic|typograph"), ("low-poly", r"low[- ]?poly|\bps1\b"),
          ("cinematic-3d", r"(cinematic|realistic|photo-?real\w*)[\w, -]{0,25}\b3[- ]?d\b|\b3[- ]?d\b[\w -]{0,15}(cinematic|realistic)"),
          ("3d", r"\b3[- ]?d\b|three[- ]dimensional"),
          ("cartoon-2d", r"cartoon|\b2[- ]?d\b|hand[- ]drawn"), ("math", r"\bmanim\b|mathematical (animation|visuali)"),
          ("mixed-media", r"mixed[- ]media|collage"), ("documentary", r"documentary"), ("product", r"product (animation|video|demo)"),
          ("abstract", r"\babstract\b"), ("motion-graphics", r"motion[- ]graphics?|infographic"),
          ("science", r"scientific visuali[sz]ation"), ("explainer", r"explainer|educational"),
          ("character", r"character(-based)? animat|original characters?"), ("faceless", r"faceless"), ("story", r"\bstory\b|storytelling")]
STYLE_NAMES = [s for s, _ in STYLES]
TWO_D, THREE_D = {"cartoon-2d", "stickman"}, {"3d", "cinematic-3d", "low-poly", "blender"}
RESOLUTIONS = {"1080p": (1080, 1920), "1440p": (1440, 2560), "4k": (2160, 3840)}
FPS = (24, 30, 60)
CAPTIONS = ("burned", "srt", "none")
AUDIO = ("narrated", "music", "silent")
LANGUAGES = "english spanish french german hindi portuguese italian japanese korean chinese arabic".split()
FIELDS = ("topic", "duration", "style", "resolution", "fps", "platform", "language", "audience", "voice", "captions", "audio")


class RequestError(ValueError):
    pass


def numbers(text):
    t = re.sub(r"\bhalf[- ](a[- ])?minute\b", "30 seconds", text.lower())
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


def durations(text):
    """Every length named, as (seconds, range or None)."""
    t = re.sub(r"\b\d+\s*(frames? per second|fps)\b", " ", numbers(text))
    scale = lambda u: 60 if u.startswith("m") else 1
    out, taken = [], []

    def add(m, value, bounds=None):
        if any(m.start() < b and m.end() > a for a, b in taken):
            return
        taken.append((m.start(), m.end()))
        out.append((value, bounds))

    for m in re.finditer(r"(?<![\w.-])(\d+)\s*(?:minutes?|mins?|m)\s*(?:and\s*)?(\d+)(?:\s*(?:seconds?|secs?|s)\b|(?=\s+(?:video|reel|short|clip|animation)\b))", t):
        add(m, int(m[1]) * 60 + int(m[2]))
    for m in re.finditer(r"(?<![\w.])(\d+(?:\.\d+)?)\s*(?:-|to|–)\s*(\d+(?:\.\d+)?)\s*-?\s*" + UNIT, t):
        b = (float(m[1]) * scale(m[3]), float(m[2]) * scale(m[3]))
        if b[0] > b[1]:
            raise RequestError("the duration range is reversed")
        add(m, sum(b) / 2, b)
    for m in re.finditer(r"(?<![\w.])(-?\d+(?:\.\d+)?)\s*-?\s*" + UNIT, t):
        if not is_decade(t, m):
            add(m, float(m[1]) * scale(m[2]))
    for m in re.finditer(r"\b(\d):([0-5]\d)\b", t):
        if not re.match(r"\s*(am|pm)", t[m.end():]):
            add(m, int(m[1]) * 60 + int(m[2]))
    return out


def check_length(v):
    if not MIN_SECONDS <= v <= MAX_SECONDS:
        raise RequestError("supported length is %d to %d seconds, got %g" % (MIN_SECONDS, MAX_SECONDS, v))


def duration(text):
    """(seconds or None, range or None)."""
    found = durations(text)
    if not found:
        return None, None
    value, bounds = found[0]
    for v in bounds or (value,):
        check_length(v)
    return round(value, 1), bounds


def fields(text):
    """'Topic: x' style lines, plus whatever free text is left."""
    got, rest = {}, []
    for line in text.splitlines():
        m = re.match(r"^\s*(%s)\s*:\s*(.+?)\s*$" % "|".join(FIELDS), line, re.I)
        if m:
            got[m[1].lower()] = m[2]
        elif line.strip() and not line.strip().startswith("/"):
            rest.append(line.strip())
    return got, " ".join(rest)


TAIL = r"\b(silent|no sound|no audio|narration|voice[- ]?over|captions?|subtitles?|srt|burn(ed)?|\d+ ?fps|4k|1440p|1080p|seconds?|secs?|minutes?|mins?|please|in (%s)|for (tik ?tok|instagram|reels?|youtube|shorts))\b" % "|".join(LANGUAGES)
END = (r"\s+(?:(?:with |and )?(?:no|without(?: any)?) (?:narration|voice[- ]?over|captions|subtitles|burned[- ]in (?:captions|subtitles))"
       r"|(?:with|and) no (?:audio|sound)|with (?:an? )?srt(?: file)?(?: only)?|for (?:tik ?tok|instagram(?: reels?)?|youtube(?: shorts)?|reels|shorts))"
       r"(?:\s*,?\s*please)?[.! ]*$")


FILLER = set("please with in no without and a an the for on long make it keep at as add burn separate file only completely totally any use include of length video reel short burned".split()) | {"don't", "burned-in"}


def is_instruction(clause):
    """True when a whole clause is production wording, not part of the subject."""
    s = clause.lower().strip(" .!")
    if not (re.search(TAIL, s) or re.search(END, " " + s)):
        return False
    s = re.sub(TAIL + r"|\b[\d.]+[- ]?(k|p)?\b", " ", s)
    for _, pattern in STYLES:
        s = re.sub(pattern, " ", s)
    return all(w in FILLER for w in re.findall(r"[a-z'-]+", s))


def peel(head, topic):
    """Move trailing instruction clauses ("..., 4K 60fps", "... with no audio") out of the subject."""
    while True:
        m = re.search(r"(?:[,;]|[.!](?=\s))\s*([^,;.!]+)[.! ]*$", topic)
        if not m or not is_instruction(m[1]):
            m = re.search("(" + END + ")", topic, re.I)
        if not m:
            return head, topic.strip(" .!?,;")
        head, topic = head + ", " + m[1].strip(" .!"), topic[:m.start()]


def split(text):
    """(format part, topic). Style words inside the topic must not choose the style."""
    m = re.search(r"\b(about|(?<=video )on|(?<=reel )on|(?<=short )on|explaining|explains|on how|on why|showing|covering|why|how|what would happen)\b", text, re.I)
    if not m:  # no "about ...": drop the command words and the length, keep the subject
        t = re.sub(r"^\s*(please\s+)?(create|make|produce|generate|i want|i need)\s+(me\s+)?(an?\s+)?", "", text.strip(), flags=re.I)
        t = re.sub(r"\b[\d.]+[- ]?(seconds?|secs?|s|minutes?|mins?)\b[- ]*", "", t, flags=re.I)
        head, t = peel("", t)
        return text + " " + head, t or text.strip()
    head, tail = text[:m.start()], text[m.start():]
    topic = re.sub(r"^(about|explaining|explains|on|showing|covering)\s+", "", tail, flags=re.I)
    mod = re.search(r"[,.;]?\s+(in|as|using|with|at|for|without|no)\s+(an?\s+)?[\w, -]{0,40}?(3[- ]?d|2[- ]?d|low[- ]?poly|cartoon|stick ?figure|kinetic|motion[- ]graphics?|blender|collage|documentary|4k|1440p|1080p|fps|captions?|narration|voice[- ]?over|subtitles?)\b[\w, -]*[.!]?$", topic, re.I)
    if mod:
        head, topic = head + " " + topic[mod.start():], topic[:mod.start()]
    return peel(head, topic)


def resolution(text):
    found = []
    for name, pattern in (("4k", r"\b(4k|2160p|2160\s*[x×]\s*3840|uhd)\b"), ("1440p", r"\b(1440p|1440\s*[x×]\s*2560|2k)\b"),
                          ("1080p", r"\b(1080p|1080\s*[x×]\s*1920|full hd)\b")):
        if re.search(pattern, text, re.I):
            found.append(name)
    return found


def interpret(text, seconds=None, style=None):
    """Requirements plus `conflicts` that the owner must settle and `notes` about choices made."""
    original = text
    got, free = fields(text)
    head, topic = split(free) if free else ("", "")
    if got.get("topic"):
        topic, head = got["topic"].strip(" ."), free
    conflicts, notes = [], []
    form = " ".join([head] + [v for k, v in got.items() if k != "topic"])

    if re.match(r"^\s*\d+(\.\d+)?\s*$", got.get("duration", "")):
        got["duration"] += " seconds"
    found = durations(got["duration"]) if got.get("duration") else (durations(head) or durations(topic))
    bounds = None
    # "...about 5 minute crafts, 20 seconds": a length set off at the end beats a number inside the subject
    end = re.search(r"(?:[,;]|\bfor\b)\s*([^,;]*)$", topic.rstrip(" .!"))
    if end and not got.get("duration") and not durations(head) and durations(end[1]) and re.match(r"\s*(\d|a |one |half )", numbers(end[1])):
        found, topic = durations(end[1]), topic[:end.start()].strip(" .,;")
    if seconds is not None:
        check_length(seconds)
    elif found:
        seconds, bounds = found[0]
        for v in bounds or (seconds,):
            check_length(v)
        seconds = round(seconds, 1)
        if len({round(v, 1) for v, _ in found}) > 1:
            conflicts.append("two different lengths: " + ", ".join("%gs" % v for v, _ in found))

    looks = [s for s, p in STYLES if re.search(p, got.get("style", "") or head, re.I)]
    if "cinematic-3d" in looks:
        looks = [s for s in looks if s != "3d"]
    if style:
        if style not in STYLE_NAMES:
            raise RequestError("unknown style %s; choose from %s" % (style, ", ".join(STYLE_NAMES)))
        looks = [style] + [s for s in looks if s != style]
    elif set(looks) & TWO_D and set(looks) & THREE_D and "mixed-media" not in looks and not re.search(r"\b(mix|combine|hybrid)", form, re.I):
        conflicts.append("both 2D and 3D looks are asked for")

    sizes = resolution(got.get("resolution", "") or head) or resolution(topic if not got else "")
    if len(sizes) > 1:
        conflicts.append("two different resolutions: " + ", ".join(sizes))
    width, height = RESOLUTIONS[sizes[0] if sizes else "1080p"]
    rates = [int(x) for x in re.findall(r"\b(\d+)\s*(?:fps|frames per second)\b", form + " " + got.get("fps", ""), re.I)]
    if not rates and got.get("fps", "").strip().isdigit():
        rates = [int(got["fps"])]
    if rates and rates[0] not in FPS:
        raise RequestError("frame rate must be one of %s" % (FPS,))
    if len(set(rates)) > 1:
        conflicts.append("two different frame rates")

    said = lambda p: re.search(p, form, re.I)  # instructions only; the subject cannot switch the sound off
    silent = (said(r"\b(completely silent|totally silent|no sound|no audio|without (any )?(sound|audio))\b")
              or said(r"(^|,)\s*silent\s*(,|$)") or got.get("audio", "").lower() == "silent")
    quiet = said(r"\b(no|without( any)?) (narration|voice[- ]?over)\b|\bdon'?t (add|use|include) (a |any )?(narration|voice)|\bnon-narrated\b|\bsilent (video|reel|short|animation)\b|\bmusic only\b")
    audio = "silent" if silent else "music" if quiet else "narrated"
    if audio != "narrated" and re.search(r"\b(with|add) (a )?(voice[- ]?over|narration)\b", form, re.I):
        conflicts.append("narration is both asked for and refused")
    srt_only = said(r"\b(srt|caption file|subtitle file)\b|\bno burned|\bwithout burn|\bdon'?t burn") or got.get("captions", "").lower() == "srt"
    if said(r"\b(no|without( any)?) (captions|subtitles)\b|\bdon'?t (add|use|include) (any )?(captions|subtitles)") or got.get("captions", "").lower() in ("no", "none", "off"):
        captions = "none"
    elif audio != "narrated":
        captions = "none"
        notes.append("no narration, so captions are off")
    else:
        captions = "srt" if srt_only else "burned"

    platform = next((p for p, rx in (("tiktok", r"tik ?tok"), ("instagram", r"\breels?\b|instagram"), ("youtube", r"youtube|\bshorts\b"))
                     if re.search(rx, got.get("platform", "") or head, re.I)), "vertical")
    lead = r"^\W*(?:(?:please )?(?:make|create)(?: me)? )?(?:an? )?%s (?=\d|video|reel|short|narrat|voice|language)"
    language = next((l for l in LANGUAGES if re.search(r"\bin %s\b|\b%s (narration|voice|language)" % (l, l), form, re.I)
                     or re.search(lead % l, original.strip(), re.I)), "") or got.get("language", "").lower() or "english"
    audience = got.get("audience", "")
    m = re.search(r"\bfor (kids|children|beginners|experts|students|teenagers|adults|developers)\b", free, re.I)
    if not audience and m:
        audience = m[1].lower()
    software = [s for s, rx in (("blender", r"\b(in|using|with) blender\b|\bblender\b"), ("manim", r"\bmanim\b"),
                                ("after_effects", r"after effects"), ("premiere", r"premiere")) if re.search(rx, form, re.I)]
    fiction = bool(re.search(r"\b(fictional|fiction|fairy ?tale|made[- ]up|original characters?|humorous (animated )?story|a story (about|of) an? )", original, re.I))
    if seconds is None:
        notes.append("no length given")
    return {"original": original, "topic": topic, "seconds": seconds, "range": bounds,
            "style": looks[0] if looks else "explainer", "also": looks[1:], "width": width, "height": height,
            "fps": rates[0] if rates else 30, "platform": platform, "language": language, "audience": audience,
            "voice": got.get("voice", ""), "audio_mode": audio, "narrated": audio == "narrated", "captions": captions,
            "software": software, "factual": not fiction, "cinematic": bool(re.search(r"cinematic", form, re.I)),
            "instructions": free, "conflicts": conflicts, "notes": notes}
