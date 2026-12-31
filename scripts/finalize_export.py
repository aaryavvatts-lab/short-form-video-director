#!/usr/bin/env python3
"""Render the delivery file from the project's own settings: edit + mix + captions.

  finalize_export.py <project>

An existing good final.mp4 is replaced only by a new file that passed every check.
"""
import json, os, re, sys, tempfile
from pathlib import Path
import captions, media, validate_export

TARGET = "loudnorm=I=-14:TP=-2:LRA=11"


def loudness_filter(source):
    log = media.filtered(source, "a", TARGET + ":print_format=json")
    found = re.findall(r"\{[^{}]+\}", log)
    if not found:
        raise media.MediaError("loudness analysis produced no result")
    m = json.loads(found[-1])
    if "inf" in (m["input_i"] + m["input_tp"]):
        raise media.MediaError("the audio is silent")
    return (TARGET + ":linear=true:measured_I={input_i}:measured_TP={input_tp}:measured_LRA={input_lra}"
            ":measured_thresh={input_thresh}:offset={target_offset}").format(**m)


def finalize(video, out, seconds, fps=30, width=1080, height=1920, audio=None, overlay=None, silent=False,
             allow_freeze=False, allow_upscale=False):
    """Returns what was done, including whether the picture is native resolution."""
    sw, sh, _ = media.picture(video)
    if abs(sw / sh - width / height) > 0.01:
        raise media.MediaError("the source is %dx%d; it would have to be stretched or padded to fit %dx%d" % (sw, sh, width, height))
    native = sw >= width and sh >= height
    if not native and not allow_upscale:
        raise media.MediaError("the source is only %dx%d; render it at %dx%d, or allow upscaling and say so" % (sw, sh, width, height))
    source_audio = audio or video
    if not silent and "audio" not in media.probe(source_audio)[0]:
        raise media.MediaError("there is no audio to include")
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(out.parent), prefix=".rendering-", suffix=".mp4")
    os.close(fd)
    subs = None
    try:
        chain = "scale=%d:%d:flags=lanczos,setsar=1,fps=%d" % (width, height, fps)
        if overlay:
            fd, subs = tempfile.mkstemp(prefix="captions-", suffix=".ass")
            with os.fdopen(fd, "w") as f:
                f.write(overlay)
            chain += ",ass=%s" % subs.replace("\\", "/").replace(":", "\\:")
        args = ["ffmpeg", "-v", "error", "-y", "-i", str(video)] + (["-i", str(audio)] if audio and not silent else [])
        args += ["-map", "0:v:0", "-vf", chain, "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                 "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]
        if silent:
            args += ["-an"]
        else:
            args += ["-map", "%d:a:0" % (1 if audio else 0), "-af", loudness_filter(source_audio) + ",aresample=48000,apad",
                     "-c:a", "aac", "-b:a", "192k", "-ar", "48000"]
        media.run(args + ["-t", str(seconds), "-movflags", "+faststart", tmp])
        failed = [(n, d) for n, ok, d in validate_export.check(tmp, seconds, fps, allow_freeze, width, height, silent) if not ok]
        if failed:
            raise media.MediaError("export rejected: " + "; ".join("%s (%s)" % f for f in failed))
        os.replace(tmp, out)
    finally:
        for path in (tmp, subs):
            if path and os.path.exists(path):
                os.unlink(path)
    return {"source_resolution": "%dx%d" % (sw, sh), "output_resolution": "%dx%d" % (width, height),
            "native": native, "fps": fps, "captions_burned": bool(overlay), "audio": not silent}


def from_project(folder):
    import project, validate_project
    folder = Path(folder)
    state = project.load(folder)
    edit = json.loads((folder / "08-editing/edit-decision-list.json").read_text())["output"]
    video = project.safe(folder, edit)
    if not video:
        raise media.MediaError("the edit output is outside the project")
    silent = state["audio_mode"] == "silent"
    overlay = None
    if state["captions"] == "burned":
        items = validate_project.parse_srt((folder / "10-captions/captions.srt").read_text())
        words = json.loads((folder / "04-voiceover/word-timestamps.json").read_text())["words"]
        overlay = captions.ass(validate_project.attach_words(items, words), state["width"], state["height"], state.get("caption_scale", 1.0))
    info = finalize(video, folder / "13-final/final.mp4", state["duration_s"], state["fps"], state["width"], state["height"],
                    None if silent else folder / "09-sound-design/mix.wav", overlay, silent,
                    state.get("allow_freeze", False), state.get("allow_upscale", False))
    info.update(output_sha256=project.digest(folder / "13-final/final.mp4"), made_from=project.export_record(folder, state))
    project.write_json(folder / "13-final/export-info.json", info)
    return info


def main():
    try:
        print(json.dumps(from_project(sys.argv[1])))
    except (media.MediaError, OSError, ValueError, KeyError, IndexError) as e:
        sys.exit("not exported: %s" % e)


if __name__ == "__main__":
    main()
