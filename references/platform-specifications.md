# Export contract
1080x1920, square pixels, H.264 yuv420p, AAC 48 kHz, 30 or 60 fps, length within 0.5s for both streams, faststart, -16 to -12 LUFS, true peak at or under -1 dB, no silence over 4s, no black over 0.5s, no frozen picture over 2.5s.

`finalize_export.py master.mp4 13-final/final.mp4 --seconds N [--fps 60]` enforces it and keeps the old file if the new one fails. Keep the lower and right edges clear for platform buttons.

For an intentional still passage: `project.py allow-freeze <project> --reason "..."`, then pass `--allow-freeze` to the export.
