# short-form-video-director

One skill that turns a topic and a length into a finished vertical video, using a database of video skills and a checked production workflow.

```
/short-form-video-director Make a 45-second animated video about why we dream
```

## Inside
- [`SKILLS.md`](SKILLS.md), `data/skills.json`: the skill database
- `SKILL.md`, `references/`: the director, workflow and quality standards
- `scripts/`: router, discovery, project state, artifact validators, export
- `tests/`: unit and media integration tests (`tests/run.sh`)

## How it stays honest
Each stage has its own output files and validator. A changed file makes the stages built on it stale. A video is finished only when the export passes its checks and three reviews of that exact file pass.

## Install or update
```
./install.sh /path/to/your/skills [--inventory list.md] [--plugins manifest.json] [--node-project dir]
```
The database names skills; it does not contain them. Install those you want from their own projects, under their licenses. New video skills are picked up by `scripts/discover_skills.py`.

Needs Python 3.9+, ffmpeg 6+, Node 22+ with HyperFrames or Remotion. Some skills need other apps or service keys.
