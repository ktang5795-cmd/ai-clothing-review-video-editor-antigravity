"""Re-encode an existing internal cut from its raw sources for a quality comparison.

This intentionally does not approve editorial content. An existing matching-duration
preview is required, and outputs must remain in an internal quality-test directory.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
from pathlib import Path

from backend.media_probe import probe_media
from backend.planning import load_plan, ordered_decisions, resolve_source, validate_plan
from backend.render import RenderError, _run, video_filter_chain


def reexport(plan_path: Path, sources: Path, baseline: Path, output: Path,
             ffmpeg: str, ffprobe: str, *, height: int = 1920,
             crf: int = 16, preset: str = "medium") -> dict:
    if height < 720 or height > 2160 or height % 2:
        raise RenderError("技术画质对照高度必须是 720–2160 之间的偶数")
    if crf < 0 or crf > 23 or preset not in {"fast", "medium", "slow"}:
        raise RenderError("技术画质对照参数无效")
    sources, output = sources.resolve(), output.resolve()
    if output.parent.name != "画质实验" or "内部画质对照" not in output.stem:
        raise RenderError("技术对照只能写入画质实验目录，文件名须含内部画质对照")
    if output.suffix.lower() != ".mp4" or output.exists():
        raise RenderError("输出须为尚不存在的 MP4；禁止覆盖旧版或原片")
    if output == baseline.resolve() or output == plan_path.resolve():
        raise RenderError("输出不能覆盖输入文件")
    plan = load_plan(plan_path)
    validate_plan(plan, sources, ffprobe)
    decisions = ordered_decisions(plan)
    expected_seconds = sum((d.end_time - d.start_time) / d.playback_rate
                           for d in decisions)
    baseline_info = probe_media(baseline, ffprobe)
    if abs(baseline_info.duration_seconds - expected_seconds) > 0.5:
        raise RenderError("旧预览时长与 EDL 不符，不能确认是同一版剪辑")
    width = height * 9 // 16
    if width % 2:
        width += 1
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="quality-reexport-", dir=output.parent) as directory:
        scratch = Path(directory)
        segments = []
        for number, decision in enumerate(decisions, 1):
            source = resolve_source(sources, decision.source_file)
            segment = scratch / f"segment-{number:04d}.mp4"
            _run([str(ffmpeg), "-hide_banner", "-loglevel", "error", "-y",
                  "-ss", f"{decision.start_time:.3f}",
                  "-t", f"{decision.end_time - decision.start_time:.3f}",
                  "-i", str(source), "-map", "0:v:0", "-an", "-vf",
                  video_filter_chain(width, height, decision.playback_rate),
                  "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
                  "-f", "mp4", str(segment)], f"第 {number} 段高清编码")
            segments.append(segment)
            if number % 5 == 0 or number == len(decisions):
                print(f"高清重导进度：{number}/{len(decisions)} 段", flush=True)
        concat = scratch / "segments.txt"
        concat.write_text("".join(f"file '{item.name}'\n" for item in segments),
                          encoding="utf-8")
        assembled = scratch / "assembled.mp4"
        _run([str(ffmpeg), "-hide_banner", "-loglevel", "error", "-y",
              "-f", "concat", "-safe", "0", "-i", str(concat), "-an",
              "-c:v", "copy", "-movflags", "+faststart", str(assembled)], "高清拼接")
        info = probe_media(assembled, ffprobe)
        if (abs(info.duration_seconds - baseline_info.duration_seconds) > 0.5 or
                info.width != width or info.height != height):
            raise RenderError("高清输出时长或画幅与预期不符")
        _run([str(ffmpeg), "-hide_banner", "-loglevel", "error", "-i",
              str(assembled), "-f", "null", os.devnull], "高清全片解码校验")
        os.replace(assembled, output)
    report = {
        "status": "internal_quality_comparison_not_editorial_approval",
        "plan_sha256": hashlib.sha256(plan_path.read_bytes()).hexdigest(),
        "source_root": str(sources),
        "baseline": str(baseline.resolve()),
        "output": str(output),
        "decision_count": len(decisions),
        "baseline_seconds": baseline_info.duration_seconds,
        "output_seconds": info.duration_seconds,
        "baseline_dimensions": [baseline_info.width, baseline_info.height],
        "output_dimensions": [info.width, info.height],
        "codec": "H.264", "crf": crf, "preset": preset,
        "note": "只验证从原片按旧 EDL 重导的技术画质，不解除逐款连续审片和交付门禁。",
    }
    output.with_suffix(".json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="从原片重导旧内部稿，仅用于画质对照")
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--ffprobe", default="ffprobe")
    parser.add_argument("--height", type=int, default=1920)
    parser.add_argument("--crf", type=int, default=16)
    parser.add_argument("--preset", default="medium")
    args = parser.parse_args()
    try:
        report = reexport(args.plan, args.sources, args.baseline, args.output,
                          args.ffmpeg, args.ffprobe, height=args.height,
                          crf=args.crf, preset=args.preset)
    except (RenderError, ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
