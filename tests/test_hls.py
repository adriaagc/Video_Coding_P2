import pytest
from fastapi.testclient import TestClient

from app.main import app
from services import hls, image_ops


@pytest.fixture(autouse=True)
def clear_sessions():
    hls._sessions.clear()
    yield
    hls._sessions.clear()


def test_session_and_assets(monkeypatch):
    calls = []
    monkeypatch.setattr(image_ops, "probe_video_with_ffprobe", lambda raw: {"duration_seconds": 20})

    def encode(raw, height, bitrate, duration):
        calls.append((height, bitrate, duration))
        return {"index.m3u8": b"#EXTM3U\nseg_00000.ts", "seg_00000.ts": b"segment"}

    monkeypatch.setattr(hls, "_encode", encode)
    with TestClient(app) as client:
        response = client.post("/video/hls?duration_seconds=10", files={"file": ("video.mp4", b"video")})
        assert response.status_code == 200
        url = response.json()["playlist_url"]
        master = client.get(url)
        assert master.status_code == 200
        assert "1080p/index.m3u8" in master.text
        assert "360p/index.m3u8" in master.text
        segment = client.get(url.replace("master.m3u8", "720p/seg_00000.ts"))
        assert segment.content == b"segment"
        assert client.get(url.replace("master.m3u8", "missing.ts")).status_code == 404
    assert calls == [(height, bitrate, 10) for height, bitrate in image_ops.LADDER_PROFILES]


@pytest.mark.parametrize("duration", [0, -1, float("nan"), float("inf"), 21])
def test_invalid_duration(monkeypatch, duration):
    monkeypatch.setattr(image_ops, "probe_video_with_ffprobe", lambda raw: {"duration_seconds": 20})
    with pytest.raises(image_ops.InvalidImageError):
        hls.create_session(b"video", duration)


def test_empty_and_expired_session(monkeypatch):
    with pytest.raises(image_ops.InvalidImageError):
        hls.create_session(b"")
    hls._sessions["expired"] = (0, {"master.m3u8": b"old"}, 3)
    assert hls.get_asset("expired", "master.m3u8") is None
