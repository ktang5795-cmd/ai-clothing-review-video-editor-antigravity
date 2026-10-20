"""Create local contact sheets for visual review; never modify the input files."""

from __future__ import annotations

import argparse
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
    completed = subprocess.run(command, check=False, capture_output=True)
    if completed.returncode or not completed.stdout:
        raise RuntimeError(f"无法提取画面：{path.name} @ {seconds:.1f}s")
    with Image.open(BytesIO(completed.stdout)) as image:
        return image.convert("RGB")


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
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--sources", type=Path, help="可选；没有同日期素材时仅分析成片")
    parser.add_argument("--ffmpeg", required=True)
    parser.add_argument("--ffprobe", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--interval", type=int, default=30)
    args = parser.parse_args()

    duration = probe_media(args.reference, args.ffprobe).duration_seconds
    final_items = [
        (f"{second:03d}s", frame_at(args.ffmpeg, args.reference, second))
        for second in range(0, int(duration), args.interval)
    ]
    save_sheet(final_items, args.output.with_name(args.output.stem + "_final.jpg"))

    if args.sources:
        source_items = []
        for index, path in enumerate(media_files(args.sources), 1):
            duration = probe_media(path, args.ffprobe).duration_seconds
            at = min(2, duration / 2)
            source_items.append((f"{index:02d} {path.stem[:13]} {duration:.0f}s", frame_at(args.ffmpeg, path, at)))
        save_sheet(source_items, args.output.with_name(args.output.stem + "_sources.jpg"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
