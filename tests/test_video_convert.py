"""Tests for codec conversion and the shared-volume worker protocol."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from services import image_ops


class VideoConversionTests(unittest.TestCase):
    def test_target_bitrate_replaces_quality_settings_for_all_codecs(self):
        for codec in image_ops.VIDEO_ENCODINGS:
            with self.subTest(codec=codec), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)

                def complete_job(_):
                    job, = root.iterdir()
                    args = (job / "cmd").read_text().splitlines()
                    self.assertNotIn("-crf", args)
                    self.assertEqual(args.count("-b:v"), 1)
                    self.assertEqual(args[args.index("-b:v") + 1], "1000k")
                    container = image_ops.VIDEO_ENCODINGS[codec][1]
                    (job / f"output.{container}").write_bytes(b"converted")
                    (job / "done").touch()

                with patch.object(image_ops, "MEDIA_DIR", root), patch.object(image_ops.time, "sleep", side_effect=complete_job):
                    self.assertEqual(image_ops.convert_video_with_ffmpeg(b"source", codec, bitrate_kbps=1000), b"converted")

    def test_rejects_invalid_bitrates(self):
        for bitrate in (0, 99, 100001, 1.5, True, "1000"):
            with self.subTest(bitrate=bitrate), self.assertRaises(image_ops.InvalidImageError):
                image_ops.convert_video_with_ffmpeg(b"source", "vp8", bitrate_kbps=bitrate)

    def test_worker_commands_and_downloads(self):
        for codec, encoder, container, audio in (
            ("vp8", "libvpx", "webm", "libopus"),
            ("vp9", "libvpx-vp9", "webm", "libopus"),
            ("h265", "libx265", "mp4", "aac"),
            ("av1", "libaom-av1", "webm", "libopus"),
        ):
            with self.subTest(codec=codec), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)

                def complete_job(_):
                    job, = root.iterdir()
                    self.assertTrue((job / "ready").exists())
                    self.assertEqual((job / "input").read_bytes(), b"source")
                    args = (job / "cmd").read_text().splitlines()
                    self.assertEqual(args[args.index("-c:v") + 1], encoder)
                    self.assertEqual(args[args.index("-c:a") + 1], audio)
                    self.assertEqual(args[-3:], ["-f", container, f"output.{container}"])
                    (job / f"output.{container}").write_bytes(b"converted")
                    (job / "done").touch()

                with patch.object(image_ops, "MEDIA_DIR", root), patch.object(image_ops.time, "sleep", side_effect=complete_job):
                    self.assertEqual(image_ops.convert_video_with_ffmpeg(b"source", codec), b"converted")
                self.assertEqual(list(root.iterdir()), [])

    def test_rejects_empty_and_unknown_codec(self):
        for data, codec in ((b"", "vp8"), (b"source", "other")):
            with self.subTest(codec=codec), self.assertRaises(image_ops.InvalidImageError):
                image_ops.convert_video_with_ffmpeg(data, codec)

    def test_worker_error_and_timeout_clean_up(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)

            def fail_job(_):
                job, = root.iterdir()
                (job / "err").write_text("Unknown encoder")
                (job / "error").touch()

            with patch.object(image_ops, "MEDIA_DIR", root), patch.object(image_ops.time, "sleep", side_effect=fail_job):
                with self.assertRaises(image_ops.FFmpegError):
                    image_ops.convert_video_with_ffmpeg(b"source", "vp8")
            self.assertEqual(list(root.iterdir()), [])
            with patch.object(image_ops, "MEDIA_DIR", root), self.assertRaises(image_ops.FFmpegError):
                image_ops.convert_video_with_ffmpeg(b"source", "vp8", timeout=0)
            self.assertEqual(list(root.iterdir()), [])
