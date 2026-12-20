"""Generate browser-compatible HLS renditions through the shared media worker."""

import math
import re
import shutil
import threading
import time
import uuid

from services import image_ops

SEGMENT_SECONDS = 2
SESSION_TTL = 1800
MAX_SESSION_BYTES = 256 * 1024 * 1024
MAX_CACHE_BYTES = 512 * 1024 * 1024
_sessions = {}
_lock = threading.Lock()


def _encode(raw: bytes, height: int, bitrate: int, duration: float | None) -> dict[str, bytes]:
    width = {1080: 1920, 720: 1280, 480: 854, 360: 640}[height]
    job = image_ops.MEDIA_DIR / uuid.uuid4().hex
    job.mkdir(parents=True)
    try:
        (job / "input").write_bytes(raw)
        # A fixed frame rate and closed two-second GOPs align all variants.
        scale = (f"fps=30,scale={width}:{height}:force_original_aspect_ratio=decrease:"
                 f"force_divisible_by=2,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1")
        args = ["-i", "input", "-map", "0:v:0", "-map", "0:a:0?", "-vf", scale,
                "-c:v", "libx264", "-preset", "fast", "-threads", "2", "-pix_fmt", "yuv420p",
                "-b:v", f"{bitrate}k", "-maxrate", f"{bitrate}k", "-bufsize", f"{bitrate * 2}k",
                "-g", "60", "-keyint_min", "60", "-sc_threshold", "0",
                "-flags", "+cgop", "-c:a", "aac", "-b:a", "128k"]
        if duration is not None:
            args.extend(["-t", str(duration)])
        args.extend(["-f", "hls", "-hls_time", str(SEGMENT_SECONDS), "-hls_playlist_type", "vod",
                     "-hls_flags", "independent_segments", "-hls_segment_filename", "seg_%05d.ts", "index.m3u8"])
        (job / "cmd").write_bytes(("\n".join(args) + "\n").encode())
        (job / "ready").touch()
        deadline = time.monotonic() + 900
        while time.monotonic() < deadline:
            if (job / "done").exists():
                files = {p.name: p.read_bytes() for p in job.iterdir()
                         if p.name == "index.m3u8" or re.fullmatch(r"seg_\d+\.ts", p.name)}
                if "index.m3u8" not in files:
                    raise image_ops.FFmpegError("HLS worker produced no playlist")
                return files
            if (job / "error").exists():
                message = (job / "err").read_text(errors="replace")[-1000:]
                if "unknown encoder" in message.lower():
                    raise image_ops.FFmpegError("HLS encoder unavailable")
                raise image_ops.InvalidImageError(f"HLS encoding failed: {message}")
            time.sleep(0.1)
        raise image_ops.FFmpegError("HLS encoding timed out")
    finally:
        shutil.rmtree(job, ignore_errors=True)


def create_session(raw: bytes, duration_seconds: float | None = None) -> str:
    """Encode a VOD session and retain its assets temporarily for HTTP playback."""
    if not raw:
        raise image_ops.InvalidImageError("Uploaded file is empty")
    if duration_seconds is not None and (not math.isfinite(duration_seconds) or duration_seconds <= 0):
        raise image_ops.InvalidImageError("Duration must be a positive finite number")
    info = image_ops.probe_video_with_ffprobe(raw)
    duration = info.get("duration_seconds")
    if duration_seconds is not None and (duration is None or duration_seconds > duration):
        raise image_ops.InvalidImageError("Requested duration exceeds the source duration or duration is unknown")
    assets = {}
    master = ["#EXTM3U", "#EXT-X-VERSION:3", "#EXT-X-INDEPENDENT-SEGMENTS"]
    for height, bitrate in image_ops.LADDER_PROFILES:
        width = {1080: 1920, 720: 1280, 480: 854, 360: 640}[height]
        for name, content in _encode(raw, height, bitrate, duration_seconds).items():
            assets[f"{height}p/{name}"] = content
        master.extend([f"#EXT-X-STREAM-INF:BANDWIDTH={(bitrate + 128) * 1200},RESOLUTION={width}x{height}",
                       f"{height}p/index.m3u8"])
    assets["master.m3u8"] = ("\n".join(master) + "\n").encode()
    size = sum(map(len, assets.values()))
    if size > MAX_SESSION_BYTES:
        raise image_ops.InvalidImageError("Generated stream exceeds the session size limit")
    token = uuid.uuid4().hex
    with _lock:
        _expire()
        if sum(s[2] for s in _sessions.values()) + size > MAX_CACHE_BYTES:
            raise image_ops.FFmpegError("Streaming cache is full; retry later")
        _sessions[token] = (time.monotonic() + SESSION_TTL, assets, size)
    return token


def get_asset(token: str, name: str) -> bytes | None:
    """Return only named assets from an unexpired session, without filesystem paths."""
    with _lock:
        _expire()
        session = _sessions.get(token)
        return session[1].get(name) if session else None


def _expire():
    now = time.monotonic()
    for token in list(_sessions):
        if _sessions[token][0] <= now:
            del _sessions[token]
