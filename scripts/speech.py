"""Prove that a narration file says the script, by listening to it with a local speech recogniser."""
import json, re
from difflib import SequenceMatcher
from pathlib import Path
import lib, media
from textnorm import words, stamped, critical


class SpeechError(ValueError):
    pass


def matches(a, b):
    """Pairs of equal words, in order, as (index in a, index in b)."""
    return [(x.a + i, x.b + i) for x in SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks() for i in range(x.size)]


def coverage(expected, actual):
    return len(matches(expected, actual)) / len(expected) if expected else 1.0


def transcribe(path, language="english"):
    exe = lib.transcriber()
    if not exe:
        raise SpeechError("narration cannot be verified: no local speech recogniser (faster-whisper with a cached model)")
    out = media.run([exe, "-B", str(lib.ROOT / "scripts" / "asr_worker.py"), str(path), language]).stdout
    return json.loads(out.strip().splitlines()[-1])


def verify(path, script_text, timed, language="english"):
    """Problems with a narration file; empty when the speech matches the script and the claimed timing."""
    heard = transcribe(path, language)
    if not heard:
        return ["no speech was recognised in the narration"]
    heard_words = stamped(heard)
    said = [w for w, _ in heard_words]
    script = words(script_text)
    out = []
    hits = len(matches(script, said))
    margin = max(2, int(len(script) * 0.12))  # a recogniser mishears a word now and then
    if len(script) - hits > margin:
        out.append("only %d%% of the script is heard in the narration" % (100 * hits / max(len(script), 1)))
    if len(said) - hits > margin:
        out.append("%d spoken words are not in the script" % (len(said) - hits))
    wrong = critical(script, said, language)
    if wrong:
        out.append(wrong)
    clarity = sum(h.get("probability", 1) for h in heard) / len(heard)
    if clarity < 0.5:
        out.append("speech is hard to recognise (confidence %.2f)" % clarity)
    claimed = stamped(timed)
    pairs = matches([w for w, _ in claimed], said)
    if pairs and not out:
        gaps = sorted(abs(claimed[i][1]["start"] - heard_words[j][1]["start"]) for i, j in pairs)
        if gaps[len(gaps) // 2] > 0.25 or gaps[int(len(gaps) * 0.9)] > 0.5:
            out.append("claimed word times are off by %.2fs typically" % gaps[len(gaps) // 2])
    if media.clipped_share(path) > 0.001:
        out.append("the narration is clipped")
    pauses = [float(x) for x in re.findall(r"silence_duration: ([\d.]+)", media.filtered(path, "a", "silencedetect=noise=-40dB:d=1.5"))]
    if len(pauses) > 1 or (pauses and pauses[0] > 2.5):
        out.append("long unintended pauses in the narration")
    return out
