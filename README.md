# Monster API

A FastAPI media-processing workbench with an HTML, CSS and JavaScript frontend.

## Run locally

Install Docker Desktop with Docker Compose and Python 3, then clone the repository.
From the repository root, start the API and FFmpeg worker.

```powershell
docker compose up --build
```

In another terminal, start the frontend.

```powershell
python -m http.server 5173 --directory frontend
```

Open http://localhost:5173. The API documentation is at http://localhost:8000/docs.
The frontend defaults to http://localhost:8000 and lets you change the API URL in
Backend server settings.

The API allows the two local frontend origins on port 5173 by default. Set
`CORS_ORIGINS` to a comma-separated list of origins before starting Compose to
use another address. Stop the services with `docker compose down`.

## Media inputs

Videos, archives and generated streaming segments are excluded from Git.
Upload your own image or video in the workbench. The included sample images can
also be used for image requests. No video files are needed to start the API.

## Tests

```powershell
docker compose run --rm api pytest -v
```

## Codec Wars

The benchmark script requires Docker and a local `BBB.mp4` in the repository
root. Use a 20.02-second, 480-frame source at 24000/1001 fps to match the
frame alignment in the script. Run `python scripts/codec_wars.py` to regenerate
the videos, VMAF logs, CSV and chart in `codec-wars/`. The report and chart are
versioned as results; the generated videos and frame logs are ignored.

## Streaming demonstration

The `streaming/player.html` player expects locally generated HLS playlists and
segments. Generate these from your own ladder renditions before serving the
`streaming` folder. These large media files are intentionally excluded.
