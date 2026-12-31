# Resume and revise
- `project.py status <project>` rechecks file hashes. Changed or missing files make that stage and everything built on it `stale`; unrelated stages stay completed.
- Work through `ready`. Stages listed together there are independent.
- `project.py scenes <project>` lists only the scenes that need rendering again.
- `block` records a real blocker; `reset` clears it. Only captions and sound may be `skip`ped, with a reason.
- State writes are atomic and locked. Each video has its own folder and id.
