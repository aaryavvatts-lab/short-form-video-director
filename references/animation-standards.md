# Animation standards

## Every style
- Approve one still per scene before animating. Compare them side by side.
- Character and object sheet first: proportions, colors, line weight. Reuse the same source element.
- Ease entries out, exits in. Anticipation before a big move, follow-through and overlap after it.
- One focal point per shot. Readable at phone size: nothing under 40px, text inside x 90-990, y 220-1500.
- Sample at least three frames per scene (early, middle, late) and both sides of every transition. Watch a low resolution motion preview for timing; stills cannot show it.
- Reject: static holds over 2.5s, slideshow cuts, clipped text, weak contrast, random style changes, stock-template repetition.

| Style | Design and staging | Motion | Camera and light | Method |
|---|---|---|---|---|
| 2D cartoon | Big simple shapes, thick consistent outline, clear silhouettes, layered backgrounds | Squash and stretch, anticipation, 2-4 frame holds, blinking and idle life | Gentle push and pan, parallax; flat light with one shadow tone | SVG or canvas in HyperFrames |
| 3D cinematic | Foreground, middle, background; material contrast | Weight and arcs, settle on stops, motion blur on fast moves | Motivated dolly and orbit, key, fill and rim light, depth of field | Three.js, or Blender when installed |
| Low-poly | Faceted forms, limited palette, fog for depth | Snappy, slight overshoot; optional stepped frame rate | Slow orbit, hard key light | Three.js |
| Motion graphics | Grid, hierarchy, one accent, data shown truthfully | Staggered builds, match cuts, shape morphs | 2.5D depth sparingly | HyperFrames or Remotion |
| Kinetic typography | One type family, two weights, huge key word | On the spoken word, scale and position carry meaning, never all at once | Camera moves only between phrases | HyperFrames |
| Educational explainer | Diagram first, label second, one idea per scene | Reveal in the order it is explained; highlight what is being said | Zoom to detail and back to the whole | SVG diagrams, manim for equations |
| Faceless story | Recurring subject or silhouette, consistent world, mood per act | Restrained, builds with tension | Slow push, rack of layers, light shifts with the story | Layered illustration |
| Documentary, mixed media | Licensed or own material with recorded origin | Cut-out moves, paper texture, map routes | Ken Burns with purpose | HyperFrames |

Text must be inside the frame at its largest animated size; open frames from every scene and look for cut letters, which no automatic check finds.
