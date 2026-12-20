# Task 1 — Agent setup and first task

## Setup changes

- Extended `AI_CONTEXT.md` with the P2 direction, the issue-to-review workflow and the worker's frame-probe protocol. Planned features are identified as future work.
- Added `AGENTS.md` with repository boundaries, implementation conventions, verification commands and reporting expectations.

The context helps the agent understand the project. The instructions tell it how to work in the repository and how to verify changes.

## First task

**Task given to the agent** — Add focused tests for video metadata normalization in `services/image_ops.py`, covering normal fields, fallbacks and invalid input. Keep the tests independent of the FFmpeg worker.

**Actions**

1. Inspected the existing metadata helper and endpoint tests for related coverage.
2. Added `tests/test_video_metadata.py` using deterministic ffprobe dictionaries and `unittest` cases.
3. Ran the focused tests and checked the working-tree diff.

**Verification**

```text
python -m unittest tests.test_video_metadata -v
Ran 4 tests in 0.002s
OK

git diff --check
No errors reported.
```

The local Python environment had no `pytest`, and Docker Desktop's Linux engine was unavailable. The focused tests passed using the standard-library runner. The full suite and worker integration were not run. No production behavior was changed.
