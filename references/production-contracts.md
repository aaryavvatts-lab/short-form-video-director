# File formats checked by the validators
Paths are relative to the project folder and must stay inside it. JSON may not contain NaN or Infinity.
- research: `research.md`; `sources.json` `[{"claim","url"}]` (may be `[]` for fiction)
- hook: `hooks.json` `{"candidates":[{"line","visual","clarity":1-5,"originality":1-5}],"chosen":0}`, three or more different lines
- script: `script.md`; headings, `>` quotes and `[directions]` are not spoken; narrated scripts open with the chosen hook
- direction: `creative-brief.md` with headings Art direction, Palette, Type, Characters, Camera, Motion
- voiceover: `voiceover.wav`, `word-timestamps.json` `{"source","words":[{"word","start","end"}]}`
- storyboard: `{"scenes":[{"scene","start","end","narration","purpose","visual","animation","camera", ...}]}` contiguous; narration must equal the script and fall inside its scene
- assets: `{"assets":[{"file","origin","license"}]}`
- animation: `{"composition","scenes":[{"scene","file","start","end","source","source_sha256"}]}`; renders at the target size and rate or larger; optional per-scene `offset` says where in its render a scene starts (head handles, a reused shot)
- editing: `{"output","clips":[{"file","in","out","transition_s"}]}`
- captions: `captions.srt` matching the spoken words and their times
- sound: `sound-cues.json` `{"cues":[{"time","file","gain_db"}]}`, `mix.wav`
- render: `13-final/final.mp4` and `export-info.json`, written by `finalize_export.py`
- reviews: `{"reviewed_sha256","reviewer","checks":[{"name","result":"pass|fail|unverified","finding","frames":[],"times":[]}],"defects":[{"severity":"material|minor","note","resolved"}]}`
- corrections: `{"corrections":[],"final_sha256"}`
- delivery: `13-final/publish.md` (YouTube, Instagram, TikTok sections), `cover.png` (vertical PNG), `captions.srt` when captions are on

Frame of a scene: `scripts/qc.py` names them `s01a`, `s01b`, `s01c` (start, middle, end of scene 1).
