"""Stage order, artifact paths and change tracking for one video project."""
import hashlib
from pathlib import Path

FOLDERS = ["01-research", "02-script", "03-creative-direction", "04-voiceover", "05-storyboard", "06-assets",
           "07-animation", "08-editing", "09-sound-design", "10-captions", "11-previews", "12-quality-control", "13-final"]
# stage: (upstream stages, files it must produce)
STAGES = {
    "research": ([], ["01-research/research.md", "01-research/sources.json"]),
    "script": (["research"], ["02-script/script.md"]),
    "direction": (["script"], ["03-creative-direction/creative-brief.md"]),
    "voiceover": (["script"], ["04-voiceover/voiceover.wav", "04-voiceover/word-timestamps.json"]),
    "storyboard": (["direction", "voiceover"], ["05-storyboard/storyboard.json", "05-storyboard/shot-list.json"]),
    "assets": (["storyboard"], ["06-assets/asset-manifest.json"]),
    "animation": (["assets"], ["07-animation/animation-timeline.json"]),
    "editing": (["animation"], ["08-editing/edit-decision-list.json"]),
    "sound": (["editing"], ["09-sound-design/sound-cues.json"]),
    "captions": (["voiceover"], ["10-captions/captions.srt"]),
    "render": (["editing", "sound", "captions"], ["13-final/final.mp4"]),
    "quality": (["render"], ["12-quality-control/quality-report.json"]),
}


def digest(path: Path):
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16] if path.exists() else None


def snapshot(root: Path, stage):
    return {f: digest(root / f) for up in STAGES[stage][0] for f in STAGES[up][1]}
