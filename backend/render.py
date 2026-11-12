"""Render a checked EDL to a silent portrait MP4 with FFmpeg."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path

from backend.media_probe import MediaProbeError, probe_media
from backend.planning import SECTION_ORDER, PlanError, load_plan, ordered_decisions, resolve_source, validate_plan
from backend.editorial_review import review_findings


class RenderError(RuntimeError):
    """A user-facing FFmpeg failure."""


def select_render_decisions(plan, sections: set[str] | None):
    if sections is not None and not sections.issubset(SECTION_ORDER):
        raise RenderError("未知的剪辑章节")
    selected = [item for item in ordered_decisions(plan)
                if sections is None or item.timeline_section in sections]
    if not selected:
        raise RenderError("所选章节没有片段")
    return selected


def video_filter_chain(width: int, height: int, playback_rate: float) -> str:
    """Normalize source timestamps before applying a per-decision speed change."""
    return (f"setpts=(PTS-STARTPTS)/{playback_rate:.6f},"
            f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,format=yuv420p")


def _run(command: list[str], stage: str) -> None:
    try:
        result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8",
                                errors="replace", timeout=600, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RenderError(f"{stage}失败：{exc}") from exc
    if result.returncode:
        raise RenderError(f"{stage}失败：{result.stderr[-1200:].strip()}")


def render_plan(plan_path: Path, source_root: Path, output: Path,
                ffmpeg: str | Path = "ffmpeg", ffprobe: str | Path = "ffprobe",
                height: int = 720, force: bool = False,
                sections: set[str] | None = None, review_path: Path | None = None) -> Path:
    if height < 144 or height > 2160 or height % 2:
        raise RenderError("输出高度必须是 144–2160 之间的偶数")
    plan = load_plan(plan_path)
    validate_plan(plan, source_root, ffprobe)
    selected = select_render_decisions(plan, sections)
    multiple_garments = len({item.garment_id for item in selected
                            if item.timeline_section == 'garment_body'}) > 1
    if multiple_garments and review_path is None:
        raise RenderError('整期拼接必须提供逐款审片记录，不能用草稿模式跳过')
    if plan.status != 'draft' and review_path is None:
        raise RenderError('已批准计划必须提供 --review 动作与弃选记录')
    if review_path is not None:
        try:
            ledger = json.loads(review_path.read_text(encoding='utf-8'))
            if not isinstance(ledger, dict):
                raise ValueError('审片记录必须是对象')
            findings = review_findings(plan, ledger)
        except (OSError, ValueError) as exc:
            raise RenderError(f'无法读取审片记录：{exc}') from exc
        blockers = [f for f in findings if f['code'] != 'playback_pending'
                    or plan.status != 'draft' or multiple_garments]
        if blockers:
            raise RenderError('审片未通过：' + '；'.join(f['message'] for f in blockers[:8]))
    source_root = source_root.resolve()
    output = output.resolve()
    if output == plan_path.resolve():
        raise RenderError("输出不能覆盖剪辑计划文件")
    # Some tasks keep raw files directly in the task root and renders in a child
    # results directory. A new child output is safe; an existing file there
    # could be original media, so never allow --force to replace it.
    if output.is_relative_to(source_root):
        if output.parent == source_root or output.exists():
            raise RenderError("素材目录内只能新建子目录输出，不能覆盖已有文件")
    if output.exists() and not force:
        raise RenderError(f"输出已存在；确认重渲染后使用 --force：{output}")
    if output.suffix.lower() != ".mp4":
        raise RenderError("输出文件须为 .mp4")
    output.parent.mkdir(parents=True, exist_ok=True)
    width = height * 9 // 16
    if width % 2:
        width += 1
    with tempfile.TemporaryDirectory(prefix="edit-preview-", dir=output.parent) as directory:
        scratch = Path(directory)
        segments = []
        for number, decision in enumerate(selected, 1):
            source = resolve_source(source_root, decision.source_file)
            segment = scratch / f"segment-{number:04d}.mp4"
            _run([str(ffmpeg), "-hide_banner", "-loglevel", "error", "-y",
                  "-ss", f"{decision.start_time:.3f}",
                  "-t", f"{decision.end_time - decision.start_time:.3f}",
                  "-i", str(source),
                  "-map", "0:v:0", "-an", "-vf",
                  video_filter_chain(width, height, decision.playback_rate),
                  "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                  "-f", "mp4", str(segment)], f"第 {number} 段编码")
            segments.append(segment)
        # Scratch filenames are generated internally and contain no user-controlled text.
        concat = scratch / "segments.txt"
        concat.write_text("".join(f"file '{item.name}'\n" for item in segments), encoding="utf-8")
        assembled = scratch / "assembled.mp4"
        _run([str(ffmpeg), "-hide_banner", "-loglevel", "error", "-y",
              "-f", "concat", "-safe", "0", "-i", str(concat), "-an", "-c:v", "copy",
              "-movflags", "+faststart", str(assembled)], "合成预览")
        try:
            info = probe_media(assembled, ffprobe)
        except MediaProbeError as exc:
            raise RenderError(f"输出校验失败：{exc}") from exc
        if info.duration_seconds <= 0 or info.width != width or info.height != height:
            raise RenderError("输出校验失败：时长或分辨率不符合预期")
        os.replace(assembled, output)
    return output


def main() -> int:
    parser = argparse.ArgumentParser(description="按剪辑计划生成本地无口播 MP4 预览")
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--ffprobe", default="ffprobe")
    parser.add_argument("--height", type=int, default=720)
    parser.add_argument("--force", action="store_true", help="用修改后的计划替换已有预览")
    parser.add_argument('--review', type=Path, help='动作与弃选记录；批准计划必需，草稿可仅通过抽帧检查')
    parser.add_argument("--section", action="append", choices=SECTION_ORDER,
                        help="只渲染指定章节，可重复使用；便于先检查开头总览")
    args = parser.parse_args()
    try:
        result = render_plan(args.plan, args.sources, args.output, args.ffmpeg,
                             args.ffprobe, args.height, args.force,
                             set(args.section) if args.section else None, args.review)
    except (PlanError, RenderError) as exc:
        parser.error(str(exc))
    print(f"预览已生成：{result}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
