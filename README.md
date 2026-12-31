# short-form-video-director

One skill that turns a topic and a length into a finished vertical video, using a database of video skills and a fixed production workflow.

```
/short-form-video-director Make a 45-second animated video about why we dream
```

## What is inside
- [`SKILLS.md`](SKILLS.md) and `data/skills.json`: the skill database, with stage, role, requirements and source
- `SKILL.md`: the director
- `references/`: the workflow and house style
- `scripts/`: router, dependency check, project setup, resume and export checks
- `templates/`, `tests/`

## Workflow
research → hook and script → direction → voiceover → storyboard → assets → animation → editing → sound → captions → render → three reviews → delivery

## Install
```
./install.sh /path/to/your/skills
```
The database names skills; it does not contain them. Install the ones you want from their source projects, under their own licenses. Missing ones are skipped and a fallback is used.

Needs Python 3.9+, ffmpeg and Node 22+. Some skills need their own apps or service keys.
