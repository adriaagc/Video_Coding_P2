import io
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from services import image_ops


class LadderTests(unittest.TestCase):
    def test_converter_scales_and_sets_bitrate(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)

            def finish(_):
                job, = root.iterdir()
                args = (job / "cmd").read_text().splitlines()
                self.assertEqual(args[args.index("-vf") + 1], "scale=-2:720:flags=lanczos,setsar=1")
                self.assertEqual(args[args.index("-b:v") + 1], "2800k")
                (job / "output.mp4").write_bytes(b"video")
                (job / "done").touch()

            with patch.object(image_ops, "MEDIA_DIR", root), patch.object(image_ops.time, "sleep", side_effect=finish):
                self.assertEqual(image_ops.convert_video_with_ffmpeg(b"source", "h265", bitrate_kbps=2800, height=720), b"video")

    def test_packages_each_profile_using_existing_converter(self):
        def encode(data, codec, *, bitrate_kbps, height):
            self.assertEqual(data, b"source")
            self.assertEqual(codec, "h265")
            return f"{height}:{bitrate_kbps}".encode()

        with patch.object(image_ops, "convert_video_with_ffmpeg", side_effect=encode) as converter:
            result = image_ops.create_encoding_ladder(b"source")
        self.assertEqual(converter.call_count, 4)
        with zipfile.ZipFile(io.BytesIO(result)) as archive:
            self.assertEqual(archive.namelist(), ["1080p.mp4", "720p.mp4", "480p.mp4", "360p.mp4"])
            for height, bitrate in image_ops.LADDER_PROFILES:
                self.assertEqual(archive.read(f"{height}p.mp4"), f"{height}:{bitrate}".encode())

    def test_empty_source_rejected(self):
        with self.assertRaises(image_ops.InvalidImageError):
            image_ops.create_encoding_ladder(b"")
