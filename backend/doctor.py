"""Check whether a fresh computer can run the local editing workflow."""

from __future__ import annotations

import argparse
import importlib.util
import json
import platform
import subprocess
import sys
import tempfile
from pathlib import Path

from backend.inventory import media_files
from backend.media_probe import MediaProbeError, probe_media
from backend.runtime_config import REPO_ROOT, RuntimeConfigError, configured_tools


OPTIONAL_MODULES = {
    "Pillow": "PIL",
    "OpenCV": "cv2",
    "PySceneDetect": "scenedetect",
    "faster-whisper": "faster_whisper",
}


def executable_version(path: str | None) -> dict:
    if path is None:
        return {"ok": False, "path": None, "version": None, "error": "未找到可执行文件"}
    try:
        result = subprocess.run([path, "-version"], capture_output=True, text=True,
                                encoding="utf-8", errors="replace", timeout=15, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"ok": False, "path": path, "version": None, "error": str(exc)}
    first_line = (result.stdout or result.stderr).splitlines()
    return {"ok": result.returncode == 0, "path": path,
            "version": first_line[0] if first_line else None,
            "error": None if result.returncode == 0 else (result.stderr[-500:] or "版本检查失败")}


def task_preflight(source_dir: Path, output_dir: Path, ffprobe: str | None) -> dict:
    """Check this task's inputs and scratch location without changing raw media."""
    result = {"ready": False, "sources": str(source_dir), "output": str(output_dir),
              "source_count": 0, "sample": None, "errors": []}
    try:
        files = [path for path in media_files(source_dir)
                 if "03_剪辑结果" not in path.relative_to(source_dir).parts]
        result["source_count"] = len(files)
        if not files:
            result["errors"].append("原素材目录没有可识别的视频文件")
        elif ffprobe:
            info = probe_media(files[0], ffprobe)
            result["sample"] = {"file": files[0].name,
                                "duration_seconds": info.duration_seconds,
                                "width": info.width, "height": info.height}
        else:
            result["errors"].append("ffprobe 不可用，无法验证原素材")
    except (MediaProbeError, OSError) as exc:
        result["errors"].append(f"原素材检查失败：{exc}")
    try:
        output_dir.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="editor-write-check-", dir=output_dir):
            pass
    except OSError as exc:
        result["errors"].append(f"任务输出目录无法写入：{exc}")
    result["ready"] = not result["errors"]
    return result


def doctor_report(config_path: Path | None = None, *, ffmpeg=None, ffprobe=None,
                  sources: Path | None = None, task_output: Path | None = None) -> dict:
    tools = configured_tools(config_path, ffmpeg=ffmpeg, ffprobe=ffprobe)
    required_files = {
        "repository_skill": REPO_ROOT / ".agents" / "skills" / "clothing-review-video-editor" / "SKILL.md",
        "creator_profile": REPO_ROOT / "config" / "creator-editorial-profile.json",
        "quality_gates": REPO_ROOT / ".agents" / "skills" / "clothing-review-video-editor" / "references" / "quality-gates.md",
    }
    required = {
        "python": {
            "ok": sys.version_info >= (3, 11),
            "path": sys.executable,
            "version": platform.python_version(),
            "error": None if sys.version_info >= (3, 11) else "需要 Python 3.11 或更高版本",
        },
        "ffmpeg": executable_version(tools["ffmpeg"]),
        "ffprobe": executable_version(tools["ffprobe"]),
        **{name: {"ok": path.is_file(), "path": str(path),
                  "error": None if path.is_file() else "仓库文件缺失"}
           for name, path in required_files.items()},
    }
    optional = {name: {"available": importlib.util.find_spec(module) is not None,
                       "module": module}
                for name, module in OPTIONAL_MODULES.items()}
    if (sources is None) != (task_output is None):
        raise RuntimeConfigError("--sources 和 --task-output 须同时填写")
    task = (task_preflight(sources, task_output, tools["ffprobe"])
            if sources is not None and task_output is not None else None)
    return {
        "ready": all(item["ok"] for item in required.values()) and
                 (task is None or task["ready"]),
        "repository_root": str(REPO_ROOT),
        "required": required,
        "optional_analysis": optional,
        "task": task,
        "visual_review": "not_verified_by_doctor",
        "notes": [
            "视频、历史成片、预览、模型和 runtime.local.json 不由 Git 携带。",
            "可选分析库缺失不影响基础 EDL 校验和 FFmpeg 渲染。",
            "环境检查不能证明连续审片、画面质量或整期可交付。",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="检查新电脑是否具备本地剪辑运行条件")
    parser.add_argument("--config", type=Path)
    parser.add_argument("--ffmpeg")
    parser.add_argument("--ffprobe")
    parser.add_argument("--sources", type=Path, help="本期原素材目录；与 --task-output 同时使用")
    parser.add_argument("--task-output", type=Path, help="本期结果目录，测试临时分段写入后清理")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        report = doctor_report(args.config, ffmpeg=args.ffmpeg, ffprobe=args.ffprobe,
                               sources=args.sources, task_output=args.task_output)
    except RuntimeConfigError as exc:
        parser.error(str(exc))
    rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(rendered)
    return 0 if report["ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
