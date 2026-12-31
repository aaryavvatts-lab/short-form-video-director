#!/usr/bin/env python3
"""Collect the evidence reviews must cite: frames of the current final.mp4 and machine measurements.

  qc.py <project>
"""
import json, sys
from pathlib import Path
import media, project, speech, validate_export, validate_project


def evidence(folder):
    folder = Path(folder)
    state = project.load(folder)
    d, final = state["duration_s"], folder / "13-final/final.mp4"
    silent = state["audio_mode"] == "silent"
    results = validate_export.check(str(final), d, state["fps"], state.get("allow_freeze", False), state["width"], state["height"], silent)
    problems = ["%s: %s" % (n, x) for n, ok, x in results if not ok]
    out = folder / "12-quality-control/evidence"
    out.mkdir(parents=True, exist_ok=True)
    frames = []
    for scene in json.loads((folder / "05-storyboard/storyboard.json").read_text())["scenes"]:
        a, b = scene["start"], scene["end"]
        for label, t in (("a", a + 0.08), ("b", (a + b) / 2), ("c", max(b - 0.08, a))):
            name = "s%02d%s" % (scene["scene"], label)
            path = out / (name + ".png")
            media.run(["ffmpeg", "-v", "error", "-y", "-ss", "%.3f" % min(t, d - 0.05), "-i", str(final), "-frames:v", "1",
                       "-vf", "scale=540:-2", str(path)])
            frames.append({"id": name, "scene": scene["scene"], "time": round(t, 2),
                           "file": str(path.relative_to(folder)), "sha256": project.digest(path)})
    report = {"final_sha256": project.digest(final), "frames": frames,
              "machine_checks": [{"name": n, "passed": ok, "detail": x} for n, ok, x in results]}
    if not silent:
        lufs, peak = validate_export.loudness(final)
        report["audio"] = {"lufs": lufs, "true_peak": peak, "clipped_share": media.clipped_share(final)}
    if state["audio_mode"] == "narrated":
        try:
            heard = speech.transcribe(final, state.get("language", "english"))
            said = speech.words(validate_project.spoken(folder))
            got = [w for h in heard for w in speech.words(h["word"])]
            report["narration_in_final"] = {"heard": " ".join(h["word"] for h in heard), "script_coverage": round(speech.coverage(said, got), 3)}
            if speech.coverage(said, got) < 0.9:
                problems.append("the script is not fully audible in the final mix")
        except speech.SpeechError as e:
            problems.append(str(e))
    report["problems"] = problems
    report["not_machine_checked"] = ["voice tone and naturalness", "sound design taste", "story quality", "visual appeal"]
    project.write_json(folder / "12-quality-control/evidence.json", report)
    return report


def main():
    try:
        r = evidence(sys.argv[1])
    except (ValueError, OSError, KeyError, IndexError) as e:
        sys.exit(str(e))
    print(len(r["frames"]), "frames in 12-quality-control/evidence; problems:", r["problems"] or "none")


if __name__ == "__main__":
    main()
