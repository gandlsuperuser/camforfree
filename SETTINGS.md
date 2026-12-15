# CamForFree 1.2

Open Settings in the header. The interface defaults to English and offers 16 locales. Each language can be previewed before saving. Cancel discards edits. Settings are shared across cameras on this computer.

| Local recording | Maximum width | Frames/s | H.264 CRF | AAC if available |
|---|---:|---:|---:|---:|
| Source (2K) | 2560 | Source cadence | 21 | 128 kb/s |
| High | 1920 | 15 | 23 | 96 kb/s |
| Balanced | 1280 | 12 | 26 | 64 kb/s |
| Save space | 854 | 10 | 30 | 48 kb/s |

The table shows Standard compression. Smaller files (default) adds 5 to CRF, capped at 33, with 64 kb/s AAC for 2K and High or 48 kb/s for other profiles. Resolution and frame rate are unchanged.

Choose Motion only to wait for motion before writing to disk. Motion analysis runs locally, twice per second, while connected. Keep recording enabled. Continuous mode also detects and tags movement.

Changing the recording profile or segment length reconnects an active recording. Segment targets are 1, 3 or 5 minutes. Live View renewals may end a segment early. Local transcoding does not change the source stream or re-encode existing clips.

Storage settings apply across the library. The default recording limit is 5 GB with 2 GB of disk space reserved. Increasing the reserve or decreasing the limit may remove unlocked clips immediately. The oldest unlocked clips are removed first. Photos and locked clips remain. If cleanup cannot restore sufficient space, recording waits and retries.

Run tests with `.venv/bin/python -m unittest -v`. To compare profiles using synthetic video, install ffprobe and run `.venv/bin/python compare.py`.
