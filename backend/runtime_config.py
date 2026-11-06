"""Portable, local-only runtime configuration helpers."""

from __future__ import annotations

import json
import shutil
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_LOCAL_CONFIG = REPO_ROOT / "config" / "runtime.local.json"


class RuntimeConfigError(ValueError):
    """A runtime setting is missing or cannot be understood."""


def load_runtime_config(path: Path | None = None) -> dict:
    config_path = path or DEFAULT_LOCAL_CONFIG
    if not config_path.exists():
        return {}
    try:
        payload = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise RuntimeConfigError(f"无法读取运行配置 {config_path}：{exc}") from exc
    if not isinstance(payload, dict):
        raise RuntimeConfigError(f"运行配置必须是 JSON 对象：{config_path}")
    return payload


def resolve_executable(value: str | Path | None, default: str) -> str | None:
    """Resolve either an explicit file path or a command available on PATH."""
    raw = str(value or default).strip()
    if not raw:
        return None
    candidate = Path(raw).expanduser()
    if candidate.is_absolute() or candidate.parent != Path("."):
        return str(candidate.resolve()) if candidate.is_file() else None
    found = shutil.which(raw)
    return str(Path(found).resolve()) if found else None


def configured_tools(config_path: Path | None = None, *,
                     ffmpeg: str | Path | None = None,
                     ffprobe: str | Path | None = None) -> dict[str, str | None]:
    config = load_runtime_config(config_path)
    return {
        "ffmpeg": resolve_executable(ffmpeg or config.get("ffmpeg_path"), "ffmpeg"),
        "ffprobe": resolve_executable(ffprobe or config.get("ffprobe_path"), "ffprobe"),
    }
