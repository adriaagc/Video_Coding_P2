# AI_CONTEXT.md — Video Coding API (P2)

## 1. Project Overview
A containerized FastAPI service for image and video coding experiments (migrated from Seminar 1 into a modular architecture). It exposes Practice 1 image coding endpoints and Seminar 2 video exercises, including Big Buck Bunny resizing, selectable video chroma subsampling with MP4 download (`4:4:4`, `4:2:2`, `4:2:0`), ffprobe-based video metadata inspection, and a 20-second Big Buck Bunny MP4 with AAC, MP3, and AC3 audio tracks. Practice 1 also includes BT.601 RGB-to-YUV conversion, image chroma subsampling, a custom mini-JPEG pipeline (8x8 DCT, quantization, zigzag, RLE, Huffman coding, PSNR), and a JPEG vs. JPEG2000 rate-distortion battle (PSNR & SSIM).

---

## 2. Architecture & Directory Structure

The system runs as **two unprivileged Docker Compose services** (`UID/GID 10001:10001`) with `read_only: true` filesystems, communicating asynchronously via a shared named volume (`media:/media`):

```text
├── app/                        # Presentation / HTTP layer (FastAPI ONLY)
│   ├── main.py                 # Routes, dependency wiring, and exception-to-HTTP mappers
│   └── schemas.py              # Pydantic request/response models & Enums
├── services/                   # Domain / Core logic (FRAMEWORK-INDEPENDENT: NO FastAPI imports)
│   ├── battle.py               # JPEG vs. JPEG2000 binary-search rate-distortion battle
│   ├── color_translator.py     # BT.601 RGB <-> YUV conversion, FFT LPF, zigzag helpers
│   ├── constants.py            # Shared constants (e.g., MAT8 zigzag lookup table)
│   ├── dct.py                  # 8x8 DCT-II/IDCT, JPEG quantization scaling, RLE, Huffman
│   ├── dwt.py                  # 2D Discrete Wavelet Transform (PyWavelets bior1.3)
│   ├── image_ops.py            # OpenCV operations and FFmpeg/ffprobe worker IPC
│   ├── jpeg.py                 # Mini-JPEG luma pipeline orchestrator
│   └── metrics.py              # PSNR calculation (returns 100.0 when MSE == 0)
├── ffmpeg-container/           # Isolated media worker container
│   ├── Dockerfile              # Alpine 3.21 + static FFmpeg/ffprobe 7.1 (includes libopenjpeg)
│   └── worker.sh               # POSIX /bin/sh polling loop watching /media/jobs/ every 0.1s
├── tests/                      # Pytest verification suite
│   ├── test_endpoints.py       # FastAPI TestClient & FFmpeg worker integration tests
│   └── test_first_seminar.py   # Legacy Seminar 1 unit tests
├── first_seminar.py            # Original monolithic S1 reference script (kept for S1 tests)
├── Dockerfile                  # Multi-stage Python 3.12-slim-bookworm (builder -> test -> runtime)
├── docker-compose.yml          # Hardened orchestration (healthchecks, cap_drop: ALL, 127.0.0.1:8000)
├── pytest.ini                  # Configures testpaths = tests, pythonpath = .
└── .github/workflows/tests.yml # CI pipeline running pytest with coverage inside Docker Compose
```

---

## 3. Coding Conventions & Strict Architectural Rules

1. **Strict Layer Separation (`app/` vs. `services/`):**
   - `services/` modules **must never import `fastapi` or `starlette`**.
   - `services/` functions raise plain Python domain exceptions (`InvalidImageError`, `FFmpegError`, `TargetUnreachableError`).
   - `app/main.py` catches these via `@app.exception_handler(...)` and maps them to HTTP status codes (`400`, `500`, `422`).
2. **Sync Endpoints for Blocking Work:**
   - Endpoints in `app/main.py` are intentionally defined with `def` (not `async def`) because NumPy, OpenCV, and shared-volume FFmpeg polling are blocking operations; FastAPI automatically dispatches them to a threadpool.
3. **Input Validation via Pydantic Enums & Bounds:**
   - Never accept raw strings for FFmpeg flags or modes. Use `Enum` classes in `app/schemas.py` (`ChromaMode`, `ScaleAlgorithm`) to prevent command/argument injection.
   - Validate numeric query/form inputs strictly (and guard against `inf`/`nan` floats on size targets).
4. **Color Space & Numerical Conventions:**
   - `ColorTranslator` uses **BT.601 limited range** (`Y` in `[16, 235]`, `U/V` in `[16, 240]`) on `float32` `H x W x 3` RGB arrays.
   - OpenCV (`cv2.imdecode` / `cv2.imencode`) uses BGR internally; `services/image_ops.py` always converts to/from RGB at the boundary.
   - `PSNR()` in `services/metrics.py` caps identical images (`mse == 0`) at `100` (not `float("inf")`) so JSON serialization never fails.
5. **Container Hardening Constraints:**
   - Both containers run as non-root `10001:10001` with `read_only: true` and only `/tmp` (tmpfs) and `/media` (shared volume) writable. Never write temporary files to `/code`.
   - Keep `opencv-python-headless` (never `opencv-python`) in `requirements.txt` so no X11/GL system packages are required.

---

## 4. How FFmpeg Is Called (Shared-Volume IPC Protocol)

**CRITICAL:** The `api` container does **not** have `ffmpeg` or `ffprobe` installed, and must **never** invoke either binary directly in production endpoints. (The `ffmpeg_resize` method inside `ColorTranslator` is legacy Seminar 1 code only).

Instead, `services/image_ops.py` (`resize_with_ffmpeg`, `resize_video_with_ffmpeg`, `subsample_video_with_ffmpeg`, `probe_video_with_ffprobe`, and `create_bbb_multitrack_mp4`) and `services/battle.py` (`_run`) delegate work to the media worker via a file-based job queue in `/media/jobs/<uuid>/`:

1. **API side creates job directory:** `/media/jobs/<uuid4_hex>/` and writes `input` bytes.
2. **Three job modes supported by `ffmpeg-container/worker.sh`:**
   - **Generic mode (`cmd` file — preferred for new features):** Write one FFmpeg CLI argument per line into `<job>/cmd` (paths relative to the job directory). `worker.sh` executes:
     `ffmpeg -hide_banner -nostdin -nostats -y "$@"` inside `$job`, redirecting stderr to `<job>/err`.
   - **Probe mode (`probe` marker):** Touch `<job>/probe`; the worker runs `ffprobe -v error -show_format -show_streams -of json input` and writes JSON to `<job>/output.json`.
   - **Legacy resize mode (`args` file):** Write `width\nheight\n<sws_flag_or_empty>\n` into `<job>/args`; `worker.sh` writes `<job>/output.png`.
3. **Commit & Poll:**
   - Always touch `<job>/ready` **last** (atomic signal so `worker.sh` never reads half-written files).
   - Poll every `0.1s` until `<job>/done` (read output / `err`) or `<job>/error` (raise `InvalidImageError`), or raise `FFmpegError` after `timeout` (`60.0s`).
   - Always clean up with `shutil.rmtree(job, ignore_errors=True)` inside a `finally:` block.
4. **Static Media Binaries:**
   - `ffmpeg-container/Dockerfile` copies the static `ffmpeg` and `ffprobe` binaries from `mwader/static-ffmpeg:7.1` onto `alpine:3.21` (do not replace with `apk add ffmpeg`, which lacks `libopenjpeg`).

---

## 5. How We Test

- **Primary test command (runs both `api` and `ffmpeg` containers):**
  ```bash
  docker compose build api
  docker compose run --rm api pytest -v --cov=app --cov=services --cov-report=term-missing
  ```
- **Local unit tests (without Docker):**
  `pytest` runs `tests/test_first_seminar.py` and non-FFmpeg endpoint tests; tests decorated with `@needs_ffmpeg` automatically skip if `/media` or the `ffmpeg` worker container is unreachable.
- **Testing conventions (`tests/test_endpoints.py`):**
  - Generate all test images deterministically in memory using `NumPy` (fixed `np.random.default_rng(seed)`) + `Pillow` + `io.BytesIO` — never rely on external image files on disk.
  - Validate binary image responses by checking status `200`, `content-type: image/png`, the 8-byte PNG signature, and full `Image.open(...).load()` decoding.
  - Test custom exception handlers (`InvalidImageError`, `FFmpegError`, `TargetUnreachableError`) via `monkeypatch`.

## 6. Exercise 6: MP4 Track Inspection

- `POST /video/tracks` accepts an uploaded MP4 and returns `track_count` and a `tracks` list with each stream's `index`, `type`, and `codec`.
- The endpoint calls `inspect_video_tracks` in `services/image_ops.py`, which obtains ffprobe JSON through the shared-volume worker protocol. Do not invoke ffprobe directly from the API container.
- The test `test_video_tracks_returns_count_type_and_codec_for_each_track` in `tests/test_endpoints.py` checks the HTTP response and upload wiring with mocked probe results for one H.264 video stream and AAC, MP3, and AC3 audio streams. It does not probe an actual exercise 5 output file.

## 7. Exercise 7: Macroblocks and Motion Vectors

- `POST /video/macroblocks-motion-vectors` accepts a video upload and returns a downloadable MP4.
- `services/image_ops.py` sends an FFmpeg worker job that enables decoded motion-vector export, overlays vectors with FFmpeg's `codecview` filter, and draws a 16x16 pixel grid with `drawgrid` as a macroblock-boundary visualization. Motion vector visibility depends on the input codec and whether it supplies vector side data.
- The endpoint test checks upload handling and the downloadable MP4 response with the processing function mocked. The video processing itself must be exercised through the Docker FFmpeg worker.

## 8. Exercise 8: YUV Histogram Video

- `POST /video/yuv-histogram` accepts a video upload and returns a downloadable MP4 containing the Y, U, and V histograms in parade layout.
- `services/image_ops.py` runs `format=yuv420p,histogram=display_mode=parade:components=7` through the FFmpeg worker. The `format` filter ensures the histogram is computed from YUV planes; component bits 1, 2, and 4 select Y, U, and V, and `display_mode=parade` lays them out side by side.
- The endpoint test checks upload handling and the downloadable MP4 response with the processing function mocked. Verify actual filter output through the Docker FFmpeg worker.

## 9. GOP Explorer

- `POST /video/gop-explorer` accepts a video file and query parameters `g` (default 250, minimum 1) and `bf` (default 3, range 0–16). Set `bf=0` when `g=1`.
- The worker encodes up to 15 seconds using libx264, CRF 23, the requested GOP and B-frame settings, and no audio. Scene cuts can produce I-frames before the maximum GOP interval.
- A second worker job probes the encoded frames with `-show_entries frame=pict_type,pkt_size`. The response lists frames in presentation order with zero-based indices.
- The summary counts I, P and B frames and sums their packet sizes. `total_size_bytes` excludes MP4 container overhead. An average is null when that frame type is absent. Temporary job files are removed after processing.

## 10. Local Docker Notes (Windows)

- `ffmpeg-container/worker.sh` must use LF line endings. CRLF endings caused Alpine `/bin/sh` parse errors (`: not found` and `unexpected word`), leaving the ffmpeg service unhealthy. In VS Code, change the file's line ending indicator from CRLF to LF and save.

## 11. P2 direction and agent workflow

P2 aims to extend the existing API with video upload, codec conversion (VP8, VP9, H.265 and AV1), an encoding ladder from 1080p to 360p, HLS/DASH packaging and adaptive playback. The course slide also calls for codec comparisons and a final demonstration video. These are goals for later exercises. Check each exercise's specification before choosing defaults or implementing a feature.

The suggested course workflow is to write a GitHub issue, have an agent implement it, request an AI review and decide yourself whether to merge. Record test evidence and any limitations. The repository instructions for agents are in `AGENTS.md`.

## 12. Media worker details

## 14. Adaptive streaming player

`POST /video/hls` accepts a multipart video file and optional positive
`duration_seconds`. Omit it for the full source. Requested durations beyond
the source are rejected. The worker produces aligned H.264/AAC HLS variants
using the ladder profiles at 30 fps. The response contains a relative
`playlist_url` served by `GET /video/hls/{token}/{asset}`.

The Practice 2 workbench loads hls.js from a CDN and provides manual quality
selection and Auto mode. Native HLS fallback supports automatic playback.
Streams are held in a bounded in-memory cache for 30 minutes and disappear
when the API restarts. The player requires network access to the CDN unless
hls.js is provided locally.

## 13. Encoding ladder

`POST /video/encoding-ladder` accepts a multipart `file` and returns a ZIP of H.265 MP4 renditions. It composes the existing conversion service with a scaling filter and a target video bitrate. Profiles are defined in `LADDER_PROFILES`.

| Height | Target video bitrate | Rationale |
|---|---:|---|
| 1080p | 5,000 kbps | High-detail playback on fast connections |
| 720p | 2,800 kbps | HD playback with lower bandwidth demand |
| 480p | 1,400 kbps | Moderate bandwidth and smaller screens |
| 360p | 800 kbps | Lower bandwidth and mobile fallback |

These are starting targets. Content complexity and device support affect the best settings. The scaler preserves aspect ratio and may upscale low-resolution sources, including BBB. Upscaling does not add detail. Renditions are generated sequentially and returned in memory. H.265 was selected for this ladder to reuse the existing MP4 encoder. HLS/DASH packaging is a separate step.

P2 exposes `POST /video/convert?codec=vp8|vp9|h265|av1` with a multipart `file` upload. VP8, VP9 and AV1 return WebM with Opus audio when present. H.265 returns MP4 with AAC audio. The shared worker requires the corresponding FFmpeg encoders.

The optional `bitrate_kbps` query parameter accepts integers from 100 to 100000. For example, `POST /video/convert?codec=av1&bitrate_kbps=1000` targets 1000 kbps for video. When omitted, the codec-specific quality settings remain in effect. Audio is encoded separately at 128 kbps per track. The video bitrate is a target, not a guarantee of identical output size or exact bitrate.

For Codec Wars, use the same source, target bitrate, resolution and frame rate for each codec. Record elapsed time and file size, and use ffprobe to check actual video bitrate. Compute VMAF against the aligned source using an FFmpeg build with the `libvmaf` filter. Check the filter list in the container before attempting VMAF.

Jobs use `/media/jobs/<uuid>/`. For ffprobe frame metadata, the API writes both `probe` and `frames` markers before `ready`. The worker then selects the first video stream and returns frame type and packet size in `output.json`. The normal probe mode returns format and stream metadata. See `services/image_ops.py` and `ffmpeg-container/worker.sh` for the current protocol.

Local tests can run without Docker when their dependencies are installed. For worker integration, use the Docker Compose commands in section 5. A passing test with mocked worker calls does not verify actual encoding.
