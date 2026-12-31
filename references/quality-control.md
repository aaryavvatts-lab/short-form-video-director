# Three reviews
Each review is a JSON file with the hash of the current final.mp4, so any re-render forces a new review.
1. Content: facts, hook, script, story, narration, pacing, payoff.
2. Visual: animation, graphics, consistency, camera, transitions, type, captions, composition. Look at real frames: at least three per scene and both sides of each transition.
3. Technical: export validation, audio sync, caption sync. Run `validate_export.py`; compare word times with picture at start, middle and end.

Give evidence for every check. A check you could not perform is `not run`, which blocks completion: say so instead of passing it. Fix material defects, re-render, review again. Where helper workers exist, use a fresh one for the visual review.
