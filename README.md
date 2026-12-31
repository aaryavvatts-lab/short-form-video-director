# short-form-video-director

One skill that turns a topic and a length into a finished vertical video, using a database of video skills and a production workflow that checks the real files.

```
/short-form-video-director

Topic: Why humans dream
Duration: 45 seconds
Style: 2D cartoon
Resolution: 4K
```

Plain sentences work too. Afterwards, ask for changes: "make the captions bigger", "change the ending", "export a 4K version".

It needs a coding agent with a terminal and files. A plain chat cannot render video.

## What it does
research → hook → script → direction → voice → storyboard → assets → animation → edit → captions → sound → render → three reviews → delivery

- **Modes:** narrated, music only, or silent; captions burned in, SRT only, or none.
- **Output:** MP4 H.264 at 1080x1920, 1440x2560 or 2160x3840; 24, 30 or 60 fps.
- **Checks:** narration is transcribed and compared with the script; captions must match the spoken words and times; the edit, mix and final file must actually contain what came before; changing anything reopens what depends on it.
- **Limits:** reviews must cite real frames of the current file, but no program can judge whether a video is good or that someone looked.

## Animation looks
2D, stickman, motion graphics, kinetic typography, explainers and story pieces render with HyperFrames or Remotion. Cinematic 3D needs Blender; low-poly and stylized 3D can use Three.js. A missing engine blocks or asks; it never swaps the look silently.

## Install or update
Clone somewhere outside your skills folder, then:
```
./install.sh /path/to/your/skills [--inventory list.md] [--plugins manifest.json] [--node-project dir] [--asr-python /path/to/python]
```
Needs Python 3.9+, ffmpeg 6+ with libass, Node 22+ with HyperFrames or Remotion, and faster-whisper with a downloaded model for narrated videos. macOS and Linux; not Windows. Nothing is installed or downloaded for you.

## What has been exercised
| Scenario | How |
|---|---|
| 15 s kinetic typography, no narration, native 2160x3840 | real render |
| 12 s narrated explainer, captions burned | real render, narration checked by a local recogniser |
| Caption-only revision, script or topic change, interrupted animation, failed render, missing engine, conflicting requests | automated tests |
| 30 s explainer, 45 s character story, 60 s cinematic 3D | **not produced**; 3D is blocked without Blender |
| Linux | automated tests pass on Ubuntu 24.04; real-recogniser tests skipped there, and no full video produced |

## Skill database
[`SKILLS.md`](SKILLS.md) lists skills with source and licence. It names them; it does not contain them. Install what you want from the original projects, under their licences.

## Tests
`tests/run.sh`. Tests with the real speech recogniser need it and macOS `say`; elsewhere they are reported as skipped.
