# Editing
The edit list is the whole timeline: clips in order with `in`, `out` and optional `transition_s` (crossfade overlap). The clips must add up to the duration, include every scene render, and the output must actually show them; the validator compares frames. Cut on words or beats. A color grade is fine; replacing the picture is not.

Each render starts at its first scene, and the edit must place it at the timeline's times. To reorder, change the storyboard and timeline.

# Sound
- Plan cues from the storyboard: impacts, transitions, movement, interface sounds, ambience, an original bed where it helps. Generated, owned or licensed audio only, listed in the asset manifest.
- Mix into `09-sound-design/mix.wav` at the video's length: cues on the visual hit, bed ducked about 18 dB under the voice, short fades, no clipping. The narration must be audible in the mix and the mix must reach the final file; both are checked.
- The render normalizes to about -14 LUFS with peaks under -1 dB.
- `audio_mode=music` has cues and no voice. `audio_mode=silent` has no audio stream and no sound stage. A narrated video cannot skip sound.
