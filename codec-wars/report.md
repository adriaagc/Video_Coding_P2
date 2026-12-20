# Codec Wars — BBB

The source is BBB.mp4, 848 × 480, 480 frames at 24000/1001 fps. All encodes target 1,000 kbps video with constant-bitrate constraints and omit audio. The Docker Compose FFmpeg service uses one CPU and 512 MB RAM.

| Codec | Target kbps | Actual video kbps | Encoding time (s) | File size (bytes) | VMAF |
|---|---:|---:|---:|---:|---:|
| VP8 | 1000 | 978.76 | 10.810 | 2,453,509 | 92.033 |
| VP9 | 1000 | 1059.04 | 49.317 | 2,654,377 | 94.802 |
| H265 | 1000 | 979.87 | 23.214 | 2,461,103 | 94.021 |
| AV1 | 1000 | 1033.2 | 57.381 | 2,590,105 | 95.227 |

![Comparison](comparison.svg)

Encoding time is FFmpeg's benchmark wall time. Actual video bitrate is the sum of video packet bytes multiplied by eight, divided by the source duration. File size includes container overhead. VMAF is the mean over 480 aligned frames.

The encoders may still undershoot or overshoot the shared target. Differences in actual bitrate limit direct quality comparisons. Encoder speed presets differ and affect both time and quality. Run `python scripts/codec_wars.py` from the repository root to reproduce.
