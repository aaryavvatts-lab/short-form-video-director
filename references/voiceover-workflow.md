# Voiceover and timing
1. A paid voice only with the owner's approval and a working key. Otherwise a local neural voice whose model is already on the machine, then the system voice. Never imitate a real person.
2. Measure the file. Outside 80% to 101% of the length: rewrite and regenerate, do not stretch.
3. Get word times from the voice tool or a local transcriber, set `source` to `measured`, then run `scripts/snap_words.py voiceover.wav word-timestamps.json` to correct late words after pauses. Per sentence only: `sentence`. Calculated: `estimated`, and say so in the report.
4. The narration is the master clock: storyboard, animation, captions and sound follow it.
5. No narration: set beats and use `source: beats`.
