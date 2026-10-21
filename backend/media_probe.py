"""Read media metadata with ffprobe without invoking a shell.

Paths are always passed as subprocess argument-list entries.  This matters because
the original filenames come from phones and must never be interpolated into a
command string.
"""

from __future__ import annotations

import json
import math
import subprocess
from dataclasses import asdict
from fractions import Fraction
from pathlib import Path

from backend.contracts import MediaInfo


class MediaProbeError(RuntimeError):
    """A readable, user-facing media inspection error."""


def _frame_rate(value: str | None) -> float | None:
    if not value or value == "0/0":
        return None
    try:
        return float(Fraction(value))
    except (ValueError, ZeroDivisionError):
        return None


def probe_media(path: Path, ffprobe_path: Path | str = "ffprobe") -> MediaInfo:
    """Return normalized video/audio metadata for *path*.

    The source is opened read-only by ffprobe.  A missing video stream, invalid
    JSON, unsupported format, or failed process becomes a concise MediaProbeError.
    """

    source = path.resolve()
    if not source.is_file():
        raise MediaProbeError(f"文件不存在：{source}")

    command = [
        str(ffprobe_path),
        "-v",
        "error",
        "-show_entries",
        (
            "format=duration:"
            "stream=codec_type,codec_name,width,height,avg_frame_rate,r_frame_rate"
        ),
        "-of",
        "json",
        str(source),
    ]
    try:
        completed = subprocess.run(
            command,
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )
    except subprocess.TimeoutExpired as exc:
        raise MediaProbeError(f"ffprobe 读取超时：{source.name}") from exc
    except OSError as exc:
        raise MediaProbeError(f"无法启动 ffprobe：{exc}") from exc

    if completed.returncode != 0:
        detail = completed.stderr.strip() or "未知错误"
        raise MediaProbeError(f"无法读取视频（可能格式不支持或文件损坏）：{detail}")

    try:
        payload = json.loads(completed.stdout)
        streams = payload.get("streams", [])
        video = next(stream for stream in streams if stream.get("codec_type") == "video")
        audio = next(
            (stream for stream in streams if stream.get("codec_type") == "audio"),
            None,
        )
        duration = float(payload.get("format", {}).get("duration"))
    except (KeyError, StopIteration, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise MediaProbeError("ffprobe 未返回完整的视频信息") from exc

    if not math.isfinite(duration) or duration <= 0:
        raise MediaProbeError(f"视频时长无效：{source.name}")
    if not isinstance(video.get("width"), int) or not isinstance(video.get("height"), int):
        raise MediaProbeError(f"视频分辨率无效：{source.name}")

    return MediaInfo(
        duration_seconds=duration,
        width=video.get("width"),
        height=video.get("height"),
        frame_rate=_frame_rate(video.get("avg_frame_rate") or video.get("r_frame_rate")),
        has_audio=audio is not None,
        audio_codec=audio.get("codec_name") if audio else None,
    )


def media_info_dict(path: Path, ffprobe_path: Path | str = "ffprobe") -> dict:
    """JSON-ready convenience wrapper used by the CLI and future API."""

    return asdict(probe_media(path, ffprobe_path))
