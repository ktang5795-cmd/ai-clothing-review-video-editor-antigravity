"""Local, advisory video analysis. No candidate here becomes an EDL automatically."""

from __future__ import annotations

import argparse
import importlib
import json
import shutil
import subprocess
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

from backend.media_probe import MediaProbeError, probe_media


class AssistAnalysisError(RuntimeError):
    """An analysis failure suitable for showing to the editor."""


def add_library_paths(paths: list[Path]) -> None:
    for path in reversed(paths):
        if not path.is_dir():
            raise AssistAnalysisError(f"Python 依赖目录不存在：{path}")
        sys.path.insert(0, str(path.resolve()))
    importlib.invalidate_caches()


def scene_candidates(path: Path) -> dict:
    try:
        from scenedetect import AdaptiveDetector, detect
    except ImportError as exc:
        return {"status": "unavailable", "engine": "PySceneDetect",
                "message": f"未安装 PySceneDetect/OpenCV：{exc}"}
    try:
        scenes = detect(str(path), AdaptiveDetector())
        cuts = [round(start.seconds, 3) for start, _ in scenes[1:]]
        return {"status": "ok", "engine": "PySceneDetect", "cut_times": cuts,
                "message": "仅检测画面切换；同一机位下的转身/蹲起不一定产生切点"}
    except Exception as exc:
        return {"status": "error", "engine": "PySceneDetect",
                "message": f"镜头检测失败：{exc}"}


def parse_auto_editor_v2(payload: dict, duration: float) -> list[dict]:
    """Read only candidate ranges; never trust a timeline's source path for file I/O."""
    if payload.get("version") != "2":
        raise AssistAnalysisError("Auto-Editor 时间轴不是 v2 格式")
    try:
        rate = Fraction(payload["tb"])
        effects = payload["effects"]
        clips = payload["clips"]
        if rate <= 0 or not isinstance(effects, list) or not isinstance(clips, list):
            raise ValueError("invalid timebase or clips")
        result = []
        for clip in clips:
            start, end, effect_index = clip
            if not all(isinstance(v, int) and not isinstance(v, bool) for v in clip):
                raise ValueError("clip values must be integers")
            if start < 0 or end <= start or not 0 <= effect_index < len(effects):
                raise ValueError("invalid clip range or effect")
            if not isinstance(effects[effect_index], list):
                raise ValueError("invalid effect group")
            if "cut" in effects[effect_index]:
                continue
            first, last = float(start / rate), float(end / rate)
            if last > duration + 1:
                raise ValueError("clip extends beyond source")
            result.append({"start_time": round(first, 3), "end_time": round(last, 3),
                           "reason": "画面运动候选；需人工确认是否为有效服装展示"})
        return result
    except (KeyError, TypeError, ValueError, ZeroDivisionError) as exc:
        raise AssistAnalysisError(f"Auto-Editor v2 时间轴无效：{exc}") from exc


def auto_editor_motion(path: Path, duration: float, executable: str,
                       threshold: float = 0.02) -> dict:
    if not 0 < threshold < 1:
        raise AssistAnalysisError("运动阈值须在 0–1 之间")
    try:
        with tempfile.TemporaryDirectory(prefix="motion-candidates-") as directory:
            timeline = Path(directory) / "candidates.v2"
            command = [executable, str(path), "--edit", f"motion:threshold={threshold}",
                       "--export", "v2", "-o", str(timeline)]
            completed = subprocess.run(command, capture_output=True, text=True,
                                       encoding="utf-8", errors="replace", timeout=1800)
            if completed.returncode:
                raise AssistAnalysisError(f"Auto-Editor 分析失败：{completed.stderr[-800:]}")
            payload = json.loads(timeline.read_text(encoding="utf-8"))
            candidates = parse_auto_editor_v2(payload, duration)
            return {"status": "ok", "engine": "auto-editor", "active_ranges": candidates,
                    "message": "仅供审片，低运动量不等于废镜头，高运动量不等于好镜头"}
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError, AssistAnalysisError) as exc:
        return {"status": "error", "engine": "auto-editor", "message": str(exc)}


def ffmpeg_motion(path: Path, ffmpeg: str, threshold: float = 0.02,
                  samples_per_second: int = 2) -> dict:
    """Fallback frame-difference scan on small grayscale frames; no media export."""
    if not 0 < threshold < 1 or samples_per_second not in (1, 2, 4):
        raise AssistAnalysisError("运动分析参数无效")
    try:
        import numpy as np
        width, height = 64, 112
        command = [ffmpeg, "-hide_banner", "-loglevel", "error", "-i", str(path),
                   "-an", "-vf", f"fps={samples_per_second},scale={width}:{height},format=gray",
                   "-f", "rawvideo", "-"]
        completed = subprocess.run(command, capture_output=True, timeout=1800)
        if completed.returncode:
            raise AssistAnalysisError(f"FFmpeg 运动分析失败：{completed.stderr[-800:].decode(errors='replace')}")
        raw = np.frombuffer(completed.stdout, dtype=np.uint8)
        frame_size = width * height
        if len(raw) < 2 * frame_size or len(raw) % frame_size:
            raise AssistAnalysisError("无法解码足够的连续画面")
        frames = raw.reshape(-1, frame_size).astype(np.int16)
        score = np.abs(frames[1:] - frames[:-1]).mean(axis=1) / 255.0
        active = score >= threshold
        ranges = []
        first = 0
        for i in range(1, len(active) + 1):
            if i == len(active) or active[i] != active[first]:
                start, end = first / samples_per_second, i / samples_per_second
                if end - start >= 1.0:
                    ranges.append({"start_time": round(start, 2), "end_time": round(end, 2),
                                   "kind": "motion" if bool(active[first]) else "low_motion",
                                   "mean_frame_difference": round(float(score[first:i].mean()), 4),
                                   "reason": "像素变化候选；不能直接判断动作是否有用"})
                first = i
        return {"status": "ok", "engine": "FFmpeg frame difference",
                "threshold": threshold, "ranges": ranges,
                "message": "低运动量可能是有效定姿；高运动量可能是走向机位或整理衣服"}
    except (ImportError, OSError, subprocess.TimeoutExpired, AssistAnalysisError) as exc:
        return {"status": "error", "engine": "FFmpeg frame difference", "message": str(exc)}


def speech_timeline(path: Path, model_path: Path | None, has_audio: bool,
                    ffmpeg: str = "ffmpeg") -> dict:
    if not has_audio:
        return {"status": "unavailable", "engine": "faster-whisper", "message": "视频没有音频流"}
    if model_path is None:
        return {"status": "unavailable", "engine": "faster-whisper",
                "message": "未指定本地模型目录；不会联网下载模型"}
    if not model_path.is_dir() or not (model_path / "model.bin").is_file():
        return {"status": "error", "engine": "faster-whisper",
                "message": f"本地模型目录无效：{model_path}"}
    try:
        import numpy as np
        from faster_whisper import WhisperModel
        # Decode with our local FFmpeg rather than PyAV; cached PyAV builds differ
        # in supported keyword arguments across versions.
        command = [ffmpeg, "-hide_banner", "-loglevel", "error", "-i", str(path),
                   "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"]
        completed = subprocess.run(command, capture_output=True, timeout=1800)
        if completed.returncode or not completed.stdout:
            raise AssistAnalysisError("FFmpeg 无法提取口播音频")
        audio = np.frombuffer(completed.stdout, dtype=np.int16).astype(np.float32) / 32768.0
        model = WhisperModel(str(model_path), device="cpu", compute_type="int8",
                             local_files_only=True)
        segments, info = model.transcribe(audio, language="zh", beam_size=3,
                                          vad_filter=True, word_timestamps=True)
        items = []
        for segment in segments:
            items.append({"start_time": round(segment.start, 3),
                          "end_time": round(segment.end, 3), "text": segment.text.strip(),
                          "words": [{"start_time": round(word.start, 3),
                                     "end_time": round(word.end, 3), "text": word.word}
                                    for word in (segment.words or [])]})
        return {"status": "ok", "engine": "faster-whisper", "language": info.language,
                "segments": items, "message": "自动转写需人工校对，不能单凭关键词判定违规或镜头用途"}
    except (ImportError, OSError, RuntimeError, TypeError, ValueError,
            subprocess.TimeoutExpired, AssistAnalysisError) as exc:
        return {"status": "error", "engine": "faster-whisper",
                "message": f"本地转写失败：{exc}"}


def analyze(path: Path, *, kind: str, ffmpeg: str, ffprobe: str,
            model_path: Path | None = None, auto_editor: str | None = None,
            components: set[str] | None = None) -> dict:
    if kind not in {"reference", "source"}:
        raise AssistAnalysisError("kind 必须是 reference 或 source")
    if not path.is_file():
        raise AssistAnalysisError(f"视频不存在：{path}")
    try:
        media = probe_media(path, ffprobe)
    except MediaProbeError as exc:
        raise AssistAnalysisError(f"视频无法读取：{exc}") from exc
    selected = components or {"scenes", "motion", "speech"}
    if not selected.issubset({"scenes", "motion", "speech"}):
        raise AssistAnalysisError("components 包含未知分析项")
    result = {"schema_version": 1, "input_file": str(path.resolve()), "kind": kind,
              "duration_seconds": media.duration_seconds,
              "advisory_only": True, "analysis": {}}
    if "scenes" in selected:
        result["analysis"]["scenes"] = scene_candidates(path)
    if "motion" in selected:
        executable = auto_editor or shutil.which("auto-editor")
        result["analysis"]["motion"] = (auto_editor_motion(path, media.duration_seconds,
                                                              executable) if executable else
                                          ffmpeg_motion(path, ffmpeg))
    if "speech" in selected:
        result["analysis"]["speech"] = speech_timeline(path, model_path, media.has_audio,
                                                         ffmpeg)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="本地辅助分析：切点、运动候选、口播时间轴")
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--kind", choices=["reference", "source"], required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--ffprobe", default="ffprobe")
    parser.add_argument("--model", type=Path, help="仅接受已有本地 faster-whisper 模型目录")
    parser.add_argument("--auto-editor", help="可选本地 auto-editor 可执行文件")
    parser.add_argument("--libraries", type=Path, action="append", default=[],
                        help="可选本地 Python 库目录，可重复填写")
    parser.add_argument("--component", choices=["scenes", "motion", "speech"],
                        action="append", help="只运行指定组件，可重复填写")
    args = parser.parse_args()
    try:
        add_library_paths(args.libraries)
        if args.output.resolve() == args.input.resolve():
            raise AssistAnalysisError("分析报告不能覆盖原视频")
        if args.output.exists():
            raise AssistAnalysisError(f"报告已存在，不会覆盖：{args.output}")
        report = analyze(args.input, kind=args.kind, ffmpeg=args.ffmpeg, ffprobe=args.ffprobe,
                         model_path=args.model, auto_editor=args.auto_editor,
                         components=set(args.component) if args.component else None)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                               encoding="utf-8")
    except AssistAnalysisError as exc:
        parser.error(str(exc))
    print(f"辅助分析报告：{args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
