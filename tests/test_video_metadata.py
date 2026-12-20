"""Unit tests for converting ffprobe metadata to API video information."""

import unittest

from services.image_ops import InvalidImageError, _video_info_from_probe


class VideoMetadataTests(unittest.TestCase):
    def test_normalizes_stream_and_container_fields(self):
        probe = {
            "format": {"format_name": "mov,mp4", "duration": "12.5", "size": "5000", "bit_rate": "3200"},
            "streams": [
                {"codec_type": "audio", "codec_name": "aac"},
                {"codec_type": "video", "codec_name": "h264", "profile": "High", "level": 40,
                 "width": 1920, "height": 1080, "avg_frame_rate": "30000/1001", "pix_fmt": "yuv420p"},
            ],
        }
        info = _video_info_from_probe(probe, 123)
        self.assertEqual(info, {
            "container_format": "mov,mp4", "duration_seconds": 12.5, "size_bytes": 5000,
            "bitrate_bps": 3200, "video_codec": "h264", "profile": "High", "level": 40,
            "width": 1920, "height": 1080, "fps": 29.97, "pixel_format": "yuv420p", "audio_codec": "aac",
        })

    def test_falls_back_to_uploaded_size_and_video_duration(self):
        probe = {"streams": [{"codec_type": "video", "duration": "4", "r_frame_rate": "0/0"}]}
        info = _video_info_from_probe(probe, 1000)
        self.assertEqual(info["duration_seconds"], 4.0)
        self.assertEqual(info["size_bytes"], 1000)
        self.assertEqual(info["bitrate_bps"], 2000)
        self.assertIsNone(info["fps"])
        self.assertIsNone(info["audio_codec"])

    def test_nonfinite_duration_is_ignored(self):
        probe = {"format": {"duration": "NaN"}, "streams": [{"codec_type": "video", "duration": "2"}]}
        self.assertEqual(_video_info_from_probe(probe, 100)["duration_seconds"], 2.0)

    def test_rejects_missing_video_and_invalid_structure(self):
        for probe in (None, {"streams": "invalid"}, {"streams": [{"codec_type": "audio"}]}):
            with self.subTest(probe=probe), self.assertRaises(InvalidImageError):
                _video_info_from_probe(probe, 100)
