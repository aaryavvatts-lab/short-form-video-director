# Engine selection
`scripts/engines.py` decides; `route.py` shows the result.

| Look | Preferred | Allowed fallback |
|---|---|---|
| Cinematic or realistic 3D, Blender named | Blender | Three.js, lower quality, only with approval |
| Stylized 3D | Blender or Three.js | |
| Low-poly | Three.js or Blender | |
| 2D, stickman, motion graphics, typography, explainers, documentary, story | HyperFrames or Remotion | |
| Mathematics | manim | HyperFrames or Remotion, lower quality, with approval |

An HTML engine is never a silent stand-in for 3D: the result is `blocked` until the software is installed or the owner accepts the change (`project.py accept-engine <project> --reason "..."`, then `set engine=...` and `reset <project> animation`).

HyperFrames renders vector compositions natively at 4K with `--resolution portrait-4k` (compose at 1080x1920). Bitmap assets inside them must themselves be large enough.

Hybrid work is fine: render 3D scenes to clips, place them in one composition, master with ffmpeg. One composition has one owner.

Before rendering a heavy scene, render a few frames, time them and multiply out to the frame count. Tell the owner if it will take hours. Preview at low resolution; deliver at the requested one.
