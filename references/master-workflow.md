# Master workflow
Stage ids, order, inputs and outputs are defined once in `scripts/stages.py`:

request → research → hook → script → direction and voiceover → storyboard → assets → animation → editing → sound; captions from voiceover → render → content, visual and technical reviews → corrections → delivery

For each stage:
1. `project.py next <project>`
2. `project.py start <project> <stage>`
3. Do the work with that stage's primary skill, writing only that stage's files.
4. `project.py complete <project> <stage>`; it validates the files and refuses weak ones.
5. On failure fix and retry, at most 3 times, then try a fallback skill. After that the stage is blocked: say why.

The job is finished only when `project.py status` reports `"finished": true`.
