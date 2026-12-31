"""The one stage graph. Router, project state, validators, references and tests all use it."""
# id: (title, upstream stages, output files, skill stage used for routing or None, reference)
STAGES = {
    "request": ("Request interpretation", [], ["project.json"], None, "master-workflow.md"),
    "research": ("Research", ["request"], ["01-research/research.md", "01-research/sources.json"], "research", "research-and-scripting.md"),
    "hook": ("Hook development", ["research"], ["02-script/hooks.json"], "hook", "research-and-scripting.md"),
    "script": ("Scriptwriting", ["hook"], ["02-script/script.md"], "script", "research-and-scripting.md"),
    "direction": ("Creative direction", ["script"], ["03-creative-direction/creative-brief.md"], "direction", "storyboard-and-direction.md"),
    "voiceover": ("Voiceover and timing", ["script"], ["04-voiceover/voiceover.wav", "04-voiceover/word-timestamps.json"], "voiceover", "voiceover-workflow.md"),
    "storyboard": ("Storyboard", ["direction", "voiceover"], ["05-storyboard/storyboard.json"], "storyboard", "storyboard-and-direction.md"),
    "assets": ("Assets", ["storyboard"], ["06-assets/asset-manifest.json"], "assets", "animation-engine-selection.md"),
    "animation": ("Animation", ["assets"], ["07-animation/animation-timeline.json"], "animation", "animation-standards.md"),
    "editing": ("Editing", ["animation"], ["08-editing/edit-decision-list.json"], "editing", "editing-and-sound.md"),
    "captions": ("Captions", ["voiceover"], ["10-captions/captions.srt"], "captions", "editing-and-sound.md"),
    "sound": ("Sound design and mix", ["editing"], ["09-sound-design/sound-cues.json", "09-sound-design/mix.wav"], "sound", "editing-and-sound.md"),
    "render": ("Render", ["editing", "captions", "sound"], ["13-final/final.mp4"], "render", "platform-specifications.md"),
    "content_review": ("Content review", ["render"], ["12-quality-control/content-review.json"], "qc", "quality-control.md"),
    "visual_review": ("Visual review", ["render"], ["12-quality-control/visual-review.json"], "qc", "quality-control.md"),
    "technical_review": ("Technical review", ["render"], ["12-quality-control/technical-review.json"], "qc", "quality-control.md"),
    "corrections": ("Corrections", ["content_review", "visual_review", "technical_review"], ["12-quality-control/corrections.json"], None, "quality-control.md"),
    "delivery": ("Final delivery", ["corrections"], ["13-final/publish.md", "13-final/cover.png", "13-final/captions.srt"], None, "master-workflow.md"),
}
STATUSES = ("pending", "running", "completed", "failed", "blocked", "stale", "skipped")
# Only these may be skipped, and only with a written reason.
SKIPPABLE = {"captions", "sound"}
RETRIES = 3
FOLDERS = ["01-research", "02-script", "03-creative-direction", "04-voiceover", "05-storyboard", "06-assets",
           "07-animation", "08-editing", "09-sound-design", "10-captions", "11-previews", "12-quality-control", "13-final"]


def downstream(stage):
    out = []
    for s, spec in STAGES.items():
        if s != stage and any(u == stage or u in out for u in spec[1]):
            out.append(s)
    return out
