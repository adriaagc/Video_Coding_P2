# Project instructions

## Start here

- Read `AI_CONTEXT.md` for the architecture, existing features and Docker workflow.
- Check the relevant code and tests before editing. Treat P2 features described as planned until implemented.
- Keep changes focused on the requested task. Preserve existing behavior and avoid unrelated refactors.

## Implementation

- Keep FastAPI routes, request models and HTTP error mapping in `app/`. Keep domain logic in `services/` independent of FastAPI and Starlette.
- Use synchronous route functions for blocking work. Validate user-controlled options with enums and bounds.
- Run FFmpeg and ffprobe through the media worker protocol in `services/image_ops.py`. Write `ready` last, use a timeout and clean up job directories in `finally`.
- Preserve RGB/BGR boundaries and the documented BT.601 conventions. Keep container hardening and LF endings for `ffmpeg-container/worker.sh`.

## Verification

- Add or update tests for behavior changed. Prefer deterministic, in-memory fixtures and mock worker calls for unit tests.
- Run focused tests first. The full integration suite uses `docker compose build api` followed by `docker compose run --rm api pytest -v --cov=app --cov=services --cov-report=term-missing`.
- State which tests ran, which were skipped and any limitations. Inspect the diff before finishing.
- For codec comparisons, use the same source and `bitrate_kbps` target, then measure actual video bitrate and quality. Keep audio settings consistent and record encoder versions.

## Task workflow

- Summarize the intended change, implement it, verify it and report the result.
- Update `AI_CONTEXT.md` when architecture, commands or conventions change. Keep future plans separate from implemented behavior.
- For a logged exercise, record the prompt, changes, commands, results and remaining limitations in the task log.
