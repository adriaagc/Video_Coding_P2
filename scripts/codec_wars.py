"""Benchmark BBB with Docker FFmpeg. Run from the repository root."""

import csv
import json
import re
import subprocess
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "codec-wars"
TARGET = 1000
CODECS = {
    "vp8": ("libvpx", "webm", ["-deadline", "good", "-cpu-used", "4"]),
    "vp9": ("libvpx-vp9", "webm", ["-deadline", "good", "-cpu-used", "4"]),
    "h265": ("libx265", "mp4", ["-preset", "fast", "-x265-params", "pools=1:frame-threads=1:strict-cbr=1", "-tag:v", "hvc1"]),
    "av1": ("libaom-av1", "webm", ["-cpu-used", "6", "-row-mt", "1"]),
}


def docker(binary, *args):
    command = [
        "docker", "compose", "run", "--rm", "--no-deps", "-T",
        "-v", f"{ROOT}:/work", "--entrypoint", binary, "ffmpeg", *args,
    ]
    return subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=True)


def chart(rows):
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="900" height="340" viewBox="0 0 900 340">',
             '<rect width="900" height="340" fill="#f8fafc"/>',
             '<g font-family="Arial,sans-serif" fill="#172033">',
             '<text x="24" y="32" font-size="22" font-weight="bold">BBB codec comparison</text>',
             '<text x="24" y="54" font-size="13">1,000 kbps target · 848 × 480 · video only</text>']
    for col, (key, title, unit, color) in enumerate([
        ("seconds", "Encoding time", "s", "#2563eb"),
        ("size_bytes", "File size", "kB", "#0f766e"),
        ("vmaf", "VMAF", "/ 100", "#9333ea"),
    ]):
        x = 24 + col * 294
        scale = 100 if key == "vmaf" else max(r[key] for r in rows) or 1
        parts.append(f'<text x="{x}" y="91" font-size="17" font-weight="bold">{title}</text>')
        for i, row in enumerate(rows):
            y = 116 + 49 * i
            value = row[key] / 1000 if key == "size_bytes" else row[key]
            width = 145 * row[key] / scale
            parts.extend([
                f'<text x="{x}" y="{y + 15}" font-size="13">{escape(row["codec"].upper())}</text>',
                f'<rect x="{x + 45}" y="{y}" width="{width:.1f}" height="22" rx="3" fill="{color}"/>',
                f'<text x="{x + 45}" y="{y + 36}" font-size="12">{value:.2f} {unit}</text>',
            ])
    parts.append('</g></svg>')
    (OUT / "comparison.svg").write_text("\n".join(parts), encoding="utf-8")


def report(rows):
    lines = [
        "# Codec Wars — BBB",
        "",
        "The source is BBB.mp4, 848 × 480, 480 frames at 24000/1001 fps. "
        "All encodes target 1,000 kbps video with constant-bitrate constraints and omit audio. "
        "The Docker Compose FFmpeg service uses one CPU and 512 MB RAM.",
        "",
        "| Codec | Target kbps | Actual video kbps | Encoding time (s) | File size (bytes) | VMAF |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for row in rows:
        lines.append(
            f'| {row["codec"].upper()} | {row["target_kbps"]} | {row["actual_video_kbps"]} | '
            f'{row["seconds"]:.3f} | {row["size_bytes"]:,} | {row["vmaf"]:.3f} |'
        )
    lines.extend([
        "",
        "![Comparison](comparison.svg)",
        "",
        "Encoding time is FFmpeg's benchmark wall time. Actual video bitrate is the "
        "sum of video packet bytes multiplied by eight, divided by the source duration. "
        "File size includes container overhead. VMAF is the mean over 480 aligned frames.",
        "",
        "The encoders may still undershoot or overshoot the shared target. "
        "Differences in actual bitrate limit direct quality comparisons. "
        "Encoder speed presets differ and affect both time and quality. "
        "Run `python scripts/codec_wars.py` from the repository root to reproduce.",
    ])
    (OUT / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    OUT.mkdir(exist_ok=True)
    rows = []
    for codec, (encoder, extension, options) in CODECS.items():
        name = f"{codec}.{extension}"
        print(f"Encoding {codec}...", flush=True)
        result = docker("ffmpeg", "-hide_banner", "-nostdin", "-y", "-benchmark",
                        "-i", "/work/BBB.mp4", "-map", "0:v:0", "-an",
                        "-c:v", encoder, "-threads", "2", "-pix_fmt", "yuv420p",
                        *options, "-b:v", f"{TARGET}k", "-minrate", f"{TARGET}k",
                        "-maxrate", f"{TARGET}k", "-bufsize", f"{TARGET * 2}k",
                        f"/work/codec-wars/{name}")
        match = re.search(r"rtime=([\d.]+)s", result.stderr)
        if not match:
            raise RuntimeError("FFmpeg benchmark time missing")
        probe = docker("ffprobe", "-v", "error", "-select_streams", "v:0",
                       "-show_entries", "packet=size:stream=duration,nb_frames",
                       "-of", "json", f"/work/codec-wars/{name}")
        data = json.loads(probe.stdout)
        packets = sum(int(p["size"]) for p in data["packets"])
        print(f"Measuring VMAF {codec}...", flush=True)
        log = f"{codec}-vmaf.json"
        # Match frames by index using the source's 24000/1001 frame rate.
        graph = ("[0:v]settb=AVTB,setpts=N*1001/(24000*TB)[dist];"
                 "[1:v]settb=AVTB,setpts=N*1001/(24000*TB)[ref];"
                 f"[dist][ref]libvmaf=log_fmt=json:log_path=/work/codec-wars/{log}:n_threads=1")
        docker("ffmpeg", "-hide_banner", "-nostdin", "-i", f"/work/codec-wars/{name}",
               "-i", "/work/BBB.mp4", "-filter_complex", graph, "-an", "-f", "null", "-")
        vmaf = json.loads((OUT / log).read_text(encoding="utf-8"))
        frames = len(vmaf["frames"])
        if frames != 480:
            raise RuntimeError(f"Expected 480 VMAF frames, got {frames}")
        rows.append({"codec": codec, "target_kbps": TARGET,
                     "actual_video_kbps": round(packets * 8 / (480 * 1001 / 24000) / 1000, 2),
                     "seconds": float(match.group(1)), "size_bytes": (OUT / name).stat().st_size,
                     "vmaf": round(vmaf["pooled_metrics"]["vmaf"]["mean"], 3)})
        print(rows[-1], flush=True)
    with (OUT / "results.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    chart(rows)
    report(rows)


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        print(exc.stderr, flush=True)
        raise
