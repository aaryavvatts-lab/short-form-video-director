# File formats checked by the validators
- research: `research.md` (200+ characters), `sources.json` `[{"claim","url"}]`
- hook: `hooks.json` `{"candidates":[{"line","visual","clarity":1-5,"originality":1-5}],"chosen":0}`
- script: `script.md`; headings, `>` quotes and `[directions]` are not spoken
- direction: `creative-brief.md` with filled headings Art direction, Palette, Type, Characters, Camera, Motion
- voiceover: `voiceover.wav` and `word-timestamps.json` `{"source":"measured|sentence|estimated","words":[{"word","start","end"}]}`; silent videos use `{"source":"beats","beats":[{"start","end"}]}`
- storyboard: `{"scenes":[...]}` contiguous from 0 to the duration; see templates
- assets: `{"assets":[{"file","origin","license"}]}`, files inside the project
- animation: `{"composition":"07-animation/...","scenes":[{"scene","file","start","end","source","source_sha256"}]}`
- editing: `{"output":"08-editing/edit.mp4","clips":[{"file","in","out"}]}`
- sound: `sound-cues.json` `{"cues":[{"time","file","gain_db"}]}` and `mix.wav`
- captions: `captions.srt`
- reviews: `{"reviewed_sha256","checks":[{"name","result":"pass|fail|not run","evidence"}],"defects":[{"severity":"material|minor","note","resolved"}]}`
- corrections: `{"corrections":[],"final_sha256"}`
- delivery: `13-final/publish.md`, `cover.png`, `captions.srt`
Paths are relative to the project folder.
