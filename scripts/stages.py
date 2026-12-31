"""The one stage graph. Router, project state, validators, references and tests all use it."""
# id: (title, upstream stages, output files, skill stage used for routing or None, production settings it depends on)
STAGES = {
    "request": ("Request interpretation", [], [], None, []),
    "research": ("Research", ["request"], ["01-research/research.md", "01-research/sources.json"], "research",
                 ["topic", "audience", "language", "factual"]),
    "hook": ("Hook development", ["research"], ["02-script/hooks.json"], "hook", ["audience", "platform"]),
    "script": ("Scriptwriting", ["hook"], ["02-script/script.md"], "script", ["duration_s", "audio_mode", "language", "instructions"]),
    "direction": ("Creative direction", ["script"], ["03-creative-direction/creative-brief.md"], "direction", ["style", "engine", "instructions"]),
    "voiceover": ("Voiceover and timing", ["script"], ["04-voiceover/voiceover.wav", "04-voiceover/word-timestamps.json"], "voiceover",
                  ["duration_s", "audio_mode", "voice", "language"]),
    "storyboard": ("Storyboard", ["direction", "voiceover"], ["05-storyboard/storyboard.json"], "storyboard", ["duration_s", "audio_mode"]),
    "assets": ("Assets", ["storyboard"], ["06-assets/asset-manifest.json"], "assets", []),
    "animation": ("Animation", ["assets"], ["07-animation/animation-timeline.json"], "animation", ["width", "height", "fps", "engine", "style"]),
    "editing": ("Editing", ["animation"], ["08-editing/edit-decision-list.json"], "editing", ["width", "height", "fps", "duration_s"]),
    "captions": ("Captions", ["voiceover"], ["10-captions/captions.srt"], "captions", ["captions", "duration_s"]),
    "sound": ("Sound design and mix", ["voiceover", "editing"], ["09-sound-design/sound-cues.json", "09-sound-design/mix.wav"], "sound",
              ["audio_mode", "duration_s"]),
    "render": ("Render", ["editing", "captions", "sound"], ["13-final/final.mp4", "13-final/export-info.json"], "render",
               ["width", "height", "fps", "duration_s", "audio_mode", "captions", "caption_scale", "allow_freeze", "allow_upscale"]),
    "content_review": ("Content review", ["render"], ["12-quality-control/content-review.json"], "qc", []),
    "visual_review": ("Visual review", ["render"], ["12-quality-control/visual-review.json"], "qc", []),
    "technical_review": ("Technical review", ["render"], ["12-quality-control/technical-review.json"], "qc", []),
    "corrections": ("Corrections", ["content_review", "visual_review", "technical_review"], ["12-quality-control/corrections.json"], None, []),
    "delivery": ("Final delivery", ["corrections"], ["13-final/publish.md", "13-final/cover.png"], None, []),
}
# the subject of the video: changing it outdates the content of every stage that makes some
for _name in ("research", "hook", "script", "direction", "voiceover", "storyboard", "assets", "animation", "editing", "captions", "sound"):
    STAGES[_name][4].extend(k for k in ("topic", "language") if k not in STAGES[_name][4])
STATUSES = ("pending", "running", "completed", "failed", "blocked", "stale", "skipped")
RETRIES = 3
FOLDERS = ["01-research", "02-script", "03-creative-direction", "04-voiceover", "05-storyboard", "06-assets",
           "07-animation", "08-editing", "09-sound-design", "10-captions", "11-previews", "12-quality-control", "13-final"]


def not_applicable(config):
    """Stages that the production mode removes, with the reason. Nothing else may be skipped."""
    out = {}
    if config.get("audio_mode") == "silent":
        out["sound"] = "the video is intentionally silent"
    if config.get("captions") == "none":
        out["captions"] = "captions are turned off"
    return out


def downstream(stage):
    out = []
    for s, spec in STAGES.items():
        if s != stage and any(u == stage or u in out for u in spec[1]):
            out.append(s)
    return out
