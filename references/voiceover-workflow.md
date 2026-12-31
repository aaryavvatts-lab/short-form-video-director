# Voice and captions
1. A paid voice only with approval and a working key; else a local neural voice already on the machine, else the system voice. Only original or authorized voices; never imitate a real person.
2. 80% to 101% of the video's length. Otherwise rewrite and regenerate; do not stretch.
3. Get word times from the voice tool or a transcriber, then `scripts/snap_words.py voiceover.wav word-timestamps.json`. Label the source honestly: `measured`, `forced-aligned`, `sentence` or `estimated`.
4. The voiceover stage listens to the file with a local recogniser (faster-whisper) and compares it with the script and your times. Without a recogniser narrated videos are blocked; ask before installing one. A word or two of recogniser error is tolerated, so listen for mispronunciations yourself.
Numbers and words like "not" or "never" must match exactly; write the script the way it should be said.
5. Captions: `scripts/captions.py <project>` builds the SRT from the word times. The render burns them with word highlighting when captions are `burned`; size with `project.py set <project> caption_scale=1.3`.
6. No narration: `word-timestamps.json` holds beats: `{"source":"beats","beats":[{"start","end"}]}`.
