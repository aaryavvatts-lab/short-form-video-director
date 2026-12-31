# Compatibility
- One engine per video. HyperFrames and Remotion do not edit the same composition; a second engine only renders separate clips placed as footage.
- Web 3D (Three.js) renders through the chosen engine.
- Blender output is image sequences or clips, never edits to the composition.
- One stage owns captions: burned captions are applied once.
- Sound libraries supply files; the edit owner places and mixes them.
- Helper workers never write the same file.

## Helper workers (optional)
Useful for research, asset batches and independent visual and technical review. Keep the producer in charge and hand each worker its input files and its one output. Without workers, do the same roles in order.
