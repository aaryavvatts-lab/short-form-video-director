# Export
`scripts/finalize_export.py <project>` renders from the project's settings: edit, mix and captions.

| resolution | pixels |
|---|---|
| 1080p (default) | 1080x1920 |
| 1440p | 1440x2560 |
| 4k | 2160x3840 |

Frame rate 24, 30 or 60. H.264 high, yuv420p, BT.709, AAC 48 kHz, faststart. The old file is replaced only when every check passes.

4K means 4K all the way: render the animation at 2160x3840. A smaller source is refused unless the owner accepts `set <project> allow_upscale=yes`, and then `export-info.json` says `"native": false`; never call that native. Nothing is stretched or padded.

An intentional still passage: `project.py allow-freeze <project> --reason "..."`.

Platforms (third-party guides, checked 2026-12; not confirmed from official help pages): 1080x1920 H.264/AAC at 30 fps uploads everywhere. YouTube Shorts may scale anything larger down to 1080p, so also keep a 1080p copy of a 4K video when posting there. Limits on length and file size change; check before publishing. Keep text clear of the lower and right edges.
