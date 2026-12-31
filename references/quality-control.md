# Three reviews
1. Content: facts against sources, hook, story, narration, pacing, payoff.
2. Visual: extract a frame every second and look: graphics, consistency, camera, transitions, type, captions, composition.
3. Technical: `python3 <here>/scripts/validate_export.py 13-final/final.mp4 --seconds N --report 12-quality-control/technical.json`, then check audio and caption sync at start, middle and end.

Fix real defects, re-render, check again. Mark a check you could not run as "not run", never as passed.
