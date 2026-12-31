"""One way to split speech into words, for every language, with numbers written one way."""
import re, unicodedata

ONES = dict(zip("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(), range(20)))
TENS = dict(zip("twenty thirty forty fifty sixty seventy eighty ninety".split(), range(20, 100, 10)))
ORDINALS = dict(zip("first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth".split(), range(1, 20)))
ORDINALS.pop("second")  # usually the unit of time
ORDINALS.update(zip("twentieth thirtieth fortieth fiftieth sixtieth seventieth eightieth ninetieth".split(), range(20, 100, 10)))
PLURAL_TENS = {w[:-1] + "ies": "%ds" % v for w, v in TENS.items()}
SCALES = {"hundred": 100, "thousand": 1000, "million": 1000000, "billion": 1000000000}
NEGATIONS = {"not", "no", "never", "none", "nothing", "nobody", "neither", "nor", "without"}
# scripts written without spaces: each character counts as a word
UNSPACED = ((0x3040, 0x30FF), (0x3400, 0x4DBF), (0x4E00, 0x9FFF), (0xF900, 0xFAFF), (0x0E00, 0x0EFF), (0xAC00, 0xD7AF))


def unspaced(ch):
    return any(a <= ord(ch) <= b for a, b in UNSPACED)


def split(text):
    """Lower-case tokens. Combining marks stay in their word."""
    t = str(text).replace("’", "'").lower()
    t = re.sub(r"(?<=\d),(?=\d{3}\b)", "", t)
    t = re.sub(r"\b([a-z]+|\d+) and a half (hundred|thousand|million|billion)\b", r"\1 point five \2", t)
    for sign, word in (("$", "dollars"), ("€", "euros"), ("£", "pounds"), ("₹", "rupees")):
        t = re.sub(re.escape(sign) + r"\s?(\d+(?:\.\d+)?)(\s(?:hundred|thousand|million|billion))?", lambda m: "%s%s %s" % (m[1], m[2] or "", word), t)
    t = t.replace("%", " percent ")
    t = re.sub(r"\b(\d+)(st|nd|rd|th)\b", r"\1", t)
    t = re.sub(r"\bcan't\b|\bcannot\b", "can not", t)
    t = re.sub(r"\bwon't\b", "will not", t)
    t = re.sub(r"n't\b", " not", t)
    out, cur = [], ""
    for i, ch in enumerate(t):
        kind = unicodedata.category(ch)[0]
        inner = ch in "'." and cur and i + 1 < len(t) and (t[i + 1].isdigit() if ch == "." else t[i + 1].isalpha()) and (ch == "'" or cur[-1].isdigit())
        if ch in ",;!?" or (ch == "." and not inner):
            out += [cur] if cur else []
            out.append("|")  # numbers do not run across punctuation
            cur = ""
        elif unspaced(ch) and kind in "LM":
            out += [cur] if cur else []
            out.append(ch)
            cur = ""
        elif kind in "LNM" or inner:
            cur += ch
        elif cur:
            out.append(cur)
            cur = ""
    return out + ([cur] if cur else [])


def _value(token):
    for table in (ONES, TENS, ORDINALS):
        if token in table:
            return table[token]
    return None


def merge(pairs):
    """[(token, payload)] with runs of number words turned into digits; the first payload is kept."""
    out, i, n = [], 0, len(pairs)
    tok = lambda k: pairs[k][0] if k < n else ""
    while i < n:
        t, payload = pairs[i]
        if t == "|":
            i += 1
            continue
        if t in PLURAL_TENS:
            out.append((PLURAL_TENS[t], payload))
            i += 1
            continue
        if re.match(r"\d+\.\d+$", t) and tok(i + 1) in SCALES:
            out.append((str(int(round(float(t) * SCALES[tok(i + 1)]))), payload))
            i += 2
            continue
        starts = _value(t) is not None or (t in ("a", "an") and tok(i + 1) in SCALES) or (t.isdigit() and tok(i + 1) in SCALES)
        if not starts:
            out.append((t, payload))
            i += 1
            continue
        total, group, j, years = 0, 0, i, None
        if t in ("a", "an"):
            group, j = 1, i + 1
        elif t.isdigit():
            group, j = int(t), i + 1
        while j < n:
            w = tok(j)
            v = _value(w)
            if w in SCALES:
                if SCALES[w] == 100:
                    group = (group or 1) * 100
                else:
                    total += (group or 1) * SCALES[w]
                    group = 0
            elif v is not None:
                tail = group % 100
                if not group or group % 100 == 0 and group:
                    group += v
                elif 20 <= tail and tail % 10 == 0 and v < 10:
                    group += v
                elif 10 <= group < 100 and v >= 10 and years is None and not total:
                    years, group = group, v  # "nineteen sixty nine", "twenty twenty"
                else:
                    break
            elif w == "oh" and 10 <= group < 100 and years is None and not total and _value(tok(j + 1)) is not None:
                years, group = group, 0  # "nineteen oh five"
            elif w == "and" and (group >= 100 or total and not group) and _value(tok(j + 1)) is not None:
                pass
            else:
                break
            j += 1
        value = total + group if years is None else years * 100 + group
        if tok(j) == "point" and _value(tok(j + 1)) is not None:
            decimals, j = "", j + 1
            while _value(tok(j)) is not None and _value(tok(j)) < 10:
                decimals, j = decimals + str(_value(tok(j))), j + 1
            scale = SCALES.get(tok(j), 0)
            if scale:
                value, j = int(round(float("%d.%s" % (value, decimals or "0")) * scale)), j + 1
            else:
                value = "%d.%s" % (value, decimals)
        out.append((str(value), payload))
        i = j
    return out


def words(text):
    return [t for t, _ in merge([(t, None) for t in split(text)])]


def stamped(timing):
    """[(token, timing entry)] for a list of {"word", "start", ...}."""
    return merge([(t, w) for w in timing for t in split(w.get("word", ""))])


def digits(tokens):
    """All the numbers run together, so "ten thirty" and "10:30" agree while "3" and "30" do not."""
    out = ""
    for i, t in enumerate(tokens):
        if re.match(r"\d", t):
            out += t
        elif t == "oh" and out and i + 1 < len(tokens) and re.match(r"\d", tokens[i + 1]):
            out += "0"
    return re.sub(r"(\d+)000000000(?!\d)", r"\g<1>000000000", out)


def critical(script, said, language="english"):
    """Why the narration may mean something else than the script: its numbers or negations differ."""
    a, b = digits(script), digits(said)
    if language != "english" and not (a and b):
        return ""  # number words of other languages are not understood, so only digits are compared
    if a != b:
        return "numbers differ between script and narration (%s against %s)" % (a or "none", b or "none")
    if language == "english":
        a, b = (sorted(t for t in x if t in NEGATIONS) for x in (script, said))
        if a != b:
            return "'not', 'no' or 'never' differ between script and narration (%s against %s)" % (a, b)
    return ""
