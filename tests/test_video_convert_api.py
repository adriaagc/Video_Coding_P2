"""HTTP contract tests for the video conversion endpoint."""

import pytest
from fastapi.testclient import TestClient

import app.main as main


@pytest.mark.parametrize("codec,extension", [("vp8", "webm"), ("vp9", "webm"), ("h265", "mp4"), ("av1", "webm")])
def test_convert_video_download(monkeypatch, codec, extension):
    calls = []

    def convert(data, target, *, bitrate_kbps=None):
        calls.append((data, target, bitrate_kbps))
        return b"converted"

    monkeypatch.setattr(main, "convert_video_with_ffmpeg", convert)
    with TestClient(main.app) as client:
        response = client.post("/video/convert", params={"codec": codec, "bitrate_kbps": 1000}, files={"file": ("source.mov", b"source", "video/quicktime")})
    assert response.status_code == 200
    assert response.content == b"converted"
    assert response.headers["content-type"] == f"video/{extension}"
    assert response.headers["content-disposition"] == f'attachment; filename="video-{codec}.{extension}"'
    assert calls == [(b"source", codec, 1000)]


def test_convert_video_rejects_unknown_codec(monkeypatch):
    monkeypatch.setattr(main, "convert_video_with_ffmpeg", lambda *args: pytest.fail("must not encode"))
    with TestClient(main.app) as client:
        response = client.post("/video/convert", params={"codec": "invalid"}, files={"file": ("source.mp4", b"source")})
    assert response.status_code == 422


def test_convert_video_rejects_empty_upload():
    with TestClient(main.app) as client:
        response = client.post("/video/convert", params={"codec": "vp8"}, files={"file": ("empty.mp4", b"")})
    assert response.status_code == 400


@pytest.mark.parametrize("bitrate", ["99", "100001", "abc", "1.5"])
def test_convert_video_rejects_invalid_bitrate(monkeypatch, bitrate):
    monkeypatch.setattr(main, "convert_video_with_ffmpeg", lambda *args, **kwargs: pytest.fail("must not encode"))
    with TestClient(main.app) as client:
        response = client.post("/video/convert", params={"codec": "vp8", "bitrate_kbps": bitrate}, files={"file": ("source.mp4", b"source")})
    assert response.status_code == 422
