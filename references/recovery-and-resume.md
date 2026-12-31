# Resume and revise
`project.py status <project>` rechecks every file, referenced asset and setting. Work through `ready`.

| Owner says | Do |
|---|---|
| stronger opening | `redo <p> hook --reason ...` |
| change the ending or script | edit `script.md`; later stages go stale by themselves |
| change the voice | `set <p> voice=...` |
| better or more cinematic animation | `redo <p> animation --reason ...` (or `direction` if the look changes) |
| improve the sound | `redo <p> sound --reason ...` |
| 4K version | `set <p> resolution=4k`, re-render the animation at that size |
| bigger captions | `set <p> caption_scale=1.3` (only the render and reviews redo) |
| rerender scene 3 | change that scene's source; `scenes <p>` lists what needs rendering; `scene-done <p> 3` after it |

A stage made stale by a changed setting or a `redo` cannot be completed with the same files. If they really still fit: `keep <p> <stage> --reason ...`, then `complete`.

Projects made with an earlier version of this skill need one new render and new reviews.

Scene cache: a scene is reused only if its source, files it loads, settings and render are unchanged. Give each scene its own source file to get per-scene reuse; a single shared composition re-renders as one.

Interrupted work: completed stages stay; `scenes` shows missing renders. A failed export leaves the previous final.mp4 in place. Locks and atomic writes need macOS or Linux.
