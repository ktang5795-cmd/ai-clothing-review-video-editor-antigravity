"""Build a read-only inventory for date-paired reference and source videos."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from backend.media_probe import MediaProbeError, media_info_dict


SUPPORTED_EXTENSIONS = {".mp4", ".mov", ".mkv", ".avi", ".webm"}


def media_files(folder: Path) -> list[Path]:
    if not folder.is_dir():
        raise MediaProbeError(f"目录不存在：{folder}")
    return sorted(
        (path for path in folder.iterdir() if path.suffix.lower() in SUPPORTED_EXTENSIONS),
        key=lambda path: path.name.casefold(),
    )


def build_inventory(reference: Path, source_dir: Path, ffprobe_path: Path | str) -> dict:
    sources = []
    errors = []
    for source in media_files(source_dir):
        try:
            sources.append(
                {"file": source.name, "path": str(source.resolve()), **media_info_dict(source, ffprobe_path)}
            )
        except MediaProbeError as exc:
            errors.append({"file": source.name, "error": str(exc)})

    return {
        "reference": {
            "file": reference.name,
            "path": str(reference.resolve()),
            **media_info_dict(reference, ffprobe_path),
        },
        "source_count": len(sources),
        "source_total_seconds": round(sum(item["duration_seconds"] for item in sources), 3),
        "sources": sources,
        "errors": errors,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="生成日期配对案例的只读媒体清单")
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--ffprobe", default="ffprobe")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    try:
        inventory = build_inventory(args.reference, args.sources, args.ffprobe)
    except MediaProbeError as exc:
        parser.error(str(exc))

    text = json.dumps(inventory, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
