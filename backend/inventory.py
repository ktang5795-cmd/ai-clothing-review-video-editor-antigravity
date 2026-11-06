"""Build a read-only inventory for loosely grouped source videos."""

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
        (path for path in folder.rglob("*") if path.is_file()
         and not path.is_symlink() and path.suffix.lower() in SUPPORTED_EXTENSIONS),
        key=lambda path: str(path.relative_to(folder)).casefold(),
    )


def build_inventory(reference: Path | None, source_dir: Path, ffprobe_path: Path | str,
                    *, include_absolute_paths: bool = False) -> dict:
    sources = []
    errors = []
    for source in media_files(source_dir):
        try:
            item = {
                    "file": source.name,
                    "relative_path": source.relative_to(source_dir).as_posix(),
                    **media_info_dict(source, ffprobe_path),
                }
            if include_absolute_paths:
                item["path"] = str(source.resolve())
            sources.append(item)
        except MediaProbeError as exc:
            errors.append({"file": source.relative_to(source_dir).as_posix(), "error": str(exc)})

    return {
        "pairing_basis": "directory_and_date_hint_only",
        "pairing_verified": False,
        "pairing_note": "同日期仅用于缩小候选范围；同款可能跨日期拍摄或补录，需画面核对。",
        "reference": (({"file": reference.name,
                         **({"path": str(reference.resolve())} if include_absolute_paths else {}),
                         **media_info_dict(reference, ffprobe_path)}) if reference else None),
        "source_count": len(sources),
        "short_source_count_under_30_seconds": sum(
            item["duration_seconds"] < 30 for item in sources
        ),
        "source_total_seconds": round(sum(item["duration_seconds"] for item in sources), 3),
        "sources": sources,
        "errors": errors,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="生成日期配对案例的只读媒体清单")
    parser.add_argument("--reference", type=Path)
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--ffprobe", default="ffprobe")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--include-absolute-paths", action="store_true",
                        help="仅用于本机临时清单；默认不写入不可迁移的绝对路径")
    args = parser.parse_args()

    try:
        inventory = build_inventory(args.reference, args.sources, args.ffprobe,
                                    include_absolute_paths=args.include_absolute_paths)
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
