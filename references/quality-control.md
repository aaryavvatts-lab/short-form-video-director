# Quality control
1. `scripts/qc.py <project>` writes `12-quality-control/evidence/` (three frames per scene) and `evidence.json`: export checks, loudness, clipping, what the recogniser hears in the final file, and a list of what no machine checked.
2. Open every frame. Watch and listen where your tools allow.
3. Write three reviews, each tied to the file's hash, each check with its own specific finding and the frames or times it rests on:
   - content: facts, hook, script, story, narration, pacing, payoff, originality
   - visual: animation, graphics, consistency, camera, transitions, type, captions, composition, lighting (must cite frames from every scene)
   - technical: encoding, audio sync, caption sync, playback
4. Fix material defects, re-render, run `qc.py` again, review again. Old reviews are rejected for a new file.

What the validator can and cannot do: it confirms the review cites real frames of this exact file and measured results. It cannot tell whether your judgement is good or that you looked. So write `unverified` for anything you did not see or hear; that blocks completion, and the owner decides. Where helper workers exist, give the visual review to a fresh one.

In the delivery note, list what nobody has judged, such as how the voice and mix sound.
