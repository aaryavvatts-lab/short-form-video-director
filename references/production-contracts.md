# Shared project files
| Stage | Writes | Contract |
|---|---|---|
| research | 01-research/research.md, sources.json | every claim has a source URL |
| script | 02-script/script.md | spoken words only, plus chosen hook |
| direction | 03-creative-direction/creative-brief.md | palette, type, characters, camera, motion |
| voiceover | 04-voiceover/voiceover.wav, word-timestamps.json | [{"word","start","end"}] in seconds |
| storyboard | 05-storyboard/storyboard.json, shot-list.json | contiguous scenes from 0 to the requested length |
| assets | 06-assets/asset-manifest.json | file, origin, license |
| animation | 07-animation/animation-timeline.json | scene, file, start, end |
| editing | 08-editing/edit-decision-list.json | ordered clips and transitions |
| sound | 09-sound-design/sound-cues.json | time, file, gain |
| captions | 10-captions/captions.srt | matches the narration |
| render | 13-final/final.mp4 | see platform-specifications |
| quality | 12-quality-control/quality-report.json | three reviews, pass or fail |

Change an upstream file and `validate_project.py` marks what depends on it as stale. Redo only those.
