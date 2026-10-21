"""Create local contact sheets for visual review; never modify the input files."""

from __future__ import annotations

import argparse
import json
import math
import subprocess
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw

from backend.inventory import media_files
from backend.media_probe import probe_media


def frame_at(ffmpeg: str, path: Path, seconds: float, width: int = 216) -> Image.Image:
    command = [
        ffmpeg, "-hide_banner", "-loglevel", "error", "-ss", str(seconds),
        "-i", str(path), "-frames:v", "1", "-vf", f"scale={width}:-1",
        "-f", "image2pipe", "-vcodec", "mjpeg", "-",
    ]
    try:
        completed = subprocess.run(command, check=False, capture_output=True, timeout=90)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError(f"提取画面失败：{path.name} @ {seconds:.1f}s：{exc}") from exc
    if completed.returncode or not completed.stdout:
        raise RuntimeError(f"无法提取画面：{path.name} @ {seconds:.1f}s")
    with Image.open(BytesIO(completed.stdout)) as image:
        return image.convert("RGB")


def sample_timestamps(duration: float, count: int = 5) -> list[float]:
    """Sample the whole take, including a short pickup's usable later seconds."""
    if not math.isfinite(duration) or duration <= 0 or count < 1:
        raise ValueError("素材时长和抽样数量必须大于零")
    return [round(min(duration - 0.05, duration * (i + 0.5) / count), 3)
            for i in range(count)]


def save_sheet(items: list[tuple[str, Image.Image]], output: Path, columns: int = 5) -> None:
    if not items:
        raise ValueError("没有可用画面")
    width = max(image.width for _, image in items)
    height = max(image.height for _, image in items)
    cell_height = height + 32
    canvas = Image.new("RGB", (width * columns, cell_height * math.ceil(len(items) / columns)), "white")
    draw = ImageDraw.Draw(canvas)
    for index, (label, image) in enumerate(items):
        x, y = index % columns * width, index // columns * cell_height
        canvas.paste(image, (x, y))
        draw.text((x + 3, y + height + 3), label[:27], fill="black")
    output.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output, quality=90)


def main() -> int:
    parser = argparse.ArgumentParser(description="只读抽样，生成本地画面拼图")
    parser.add_argument("--reference", type=Path)
    parser.add_argument("--sources", type=Path, help="可选；没有同日期素材时仅分析成片")
    parser.add_argument("--ffmpeg", required=True)
    parser.add_argument("--ffprobe", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--interval", type=int, default=30)
    parser.add_argument("--source-samples", type=int, default=5)
    args = parser.parse_args()
    if args.interval < 1 or args.source_samples < 1 or args.source_samples > 12:
        parser.error("interval 必须大于零；source-samples 必须在 1–12 之间")
    if not args.reference and not args.sources:
        parser.error("至少提供 --reference 或 --sources")

    if args.reference:
        duration = probe_media(args.reference, args.ffprobe).duration_seconds
        final_items = [
            (f"{second:03d}s", frame_at(args.ffmpeg, args.reference, second))
            for second in range(0, int(duration), args.interval)
        ]
        save_sheet(final_items, args.output.with_name(args.output.stem + "_final.jpg"))

    if args.sources:
        source_items = []
        source_index = []
        for index, path in enumerate(media_files(args.sources), 1):
            duration = probe_media(path, args.ffprobe).duration_seconds
            timestamps = sample_timestamps(duration, args.source_samples)
            source_index.append({"index": index, "relative_path": path.relative_to(args.sources).as_posix(),
                                 "duration_seconds": duration, "sample_times": timestamps})
            for at in timestamps:
                source_items.append((f"{index:02d} {at:.1f}s", frame_at(args.ffmpeg, path, at)))
        save_sheet(source_items, args.output.with_name(args.output.stem + "_sources.jpg"))
        args.output.with_name(args.output.stem + "_sources.json").write_text(
            json.dumps(source_index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
