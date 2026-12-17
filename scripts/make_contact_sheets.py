#!/usr/bin/env python3
"""Generate timecode-burned high-res contact sheets (JPG grids) for fast, timeout-free video review.

Modes:
  1. Coarse full-video review (default): 1 fps, 5x4 grid (20s per JPG), 270x480 per tile.
  2. Fine boundary inspection: pass --start, --end, and --fps 4 (0.25s per tile) on a single file.

Examples:
  # Coarse 1fps sheets for an entire episode folder (4 workers):
  python scripts/make_contact_sheets.py --input "D:/raw/ep36" --output "D:/raw/ep36/04_剪辑结果_antigravity/analysis/sheets" --workers 4

  # Fine 4fps inspection around a tricky cut (45.0s-55.0s):
  python scripts/make_contact_sheets.py --input "D:/raw/ep36/S05.mov" --output "D:/raw/ep36/04_剪辑结果_antigravity/analysis/fine" --start 45 --end 55 --fps 4
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import subprocess
import sys
from pathlib import Path

VIDEO_EXTS = {".mov", ".mp4", ".m4v", ".mkv"}
DEFAULT_EXCLUDES = {"04_剪辑结果", "04_剪辑结果_antigravity", "proxies", "outputs", "cache"}


def load_runtime_tools(repo_root: Path) -> tuple[str, str]:
    cfg = repo_root / "config" / "runtime.local.json"
    if cfg.is_file():
        try:
            data = json.loads(cfg.read_text(encoding="utf-8"))
            return data.get("ffmpeg_path") or "ffmpeg", data.get("ffprobe_path") or "ffprobe"
        except Exception:
            pass
    return "ffmpeg", "ffprobe"


def escape_drawtext_path(path_str: str) -> str:
    return path_str.replace("\\", "/").replace(":", "\\:")


def detect_font_arg() -> str:
    if os.name == "nt":
        arial = Path("C:/Windows/Fonts/arial.ttf")
        if arial.is_file():
            return f"fontfile='{escape_drawtext_path(str(arial))}':"
    return ""


def probe_duration(ffprobe: str, media: Path) -> float:
    cmd = [
        ffprobe, "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(media),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return float(res.stdout.strip())


def generate_sheets_for_file(
    media: Path,
    out_dir: Path,
    ffmpeg: str,
    ffprobe: str,
    *,
    fps: float = 1.0,
    cols: int = 5,
    rows: int = 4,
    tile_w: int = 270,
    tile_h: int = 480,
    start: float | None = None,
    end: float | None = None,
    quality: int = 4,
    label: str | None = None,
) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    duration = probe_duration(ffprobe, media)
    s0 = max(0.0, start or 0.0)
    e0 = min(duration, end) if end is not None else duration
    if e0 <= s0:
        raise ValueError(f"Invalid range {s0}-{e0}s for {media.name} (duration={duration:.2f}s)")

    tag = (label or media.stem[:10]).replace(":", "_").replace("'", "")
    font_arg = detect_font_arg()
    # Burn exact source timestamp (offset by s0) onto top-left of every tile
    pts_expr = f"%{{pts\\:hms\\:{s0:.3f}}}" if s0 > 0 else "%{pts\\:hms}"
    vf = (
        f"fps={fps:g},"
        f"scale={tile_w}:{tile_h}:force_original_aspect_ratio=decrease,"
        f"pad={tile_w}:{tile_h}:(ow-iw)/2:(oh-ih)/2:black,"
        f"drawbox=x=0:y=0:w=iw:h=26:color=black@0.65:t=fill,"
        f"drawtext={font_arg}text='{tag} {pts_expr}':"
        f"x=6:y=5:fontsize=16:fontcolor=white,"
        f"tile={cols}x{rows}:margin=2:padding=2:color=black"
    )

    stem_suffix = f"_{int(s0):03d}-{int(e0):03d}_{fps:g}fps" if (start is not None or end is not None) else ""
    pattern = out_dir / f"{media.stem[:12]}{stem_suffix}_p%02d.jpg"

    cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error"]
    if s0 > 0:
        cmd += ["-ss", f"{s0:.3f}"]
    cmd += ["-i", str(media)]
    if end is not None:
        cmd += ["-t", f"{e0 - s0:.3f}"]
    cmd += [
        "-an", "-vf", vf,
        "-fps_mode", "vfr",
        "-q:v", str(quality),
        str(pattern),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg failed on {media.name}: {res.stderr.strip()}")

    produced = sorted(out_dir.glob(f"{media.stem[:12]}{stem_suffix}_p*.jpg"))
    return {
        "file": media.name,
        "duration": round(duration, 2),
        "range": [round(s0, 2), round(e0, 2)],
        "fps": fps,
        "sheets": [p.name for p in produced],
    }


def collect_videos(input_path: Path, exclude_names: set[str]) -> list[Path]:
    if input_path.is_file():
        return [input_path]
    videos: list[Path] = []
    for item in sorted(input_path.iterdir()):
        if item.is_dir():
            if any(item.name.startswith(ex) for ex in exclude_names):
                continue
            continue
        if item.suffix.lower() in VIDEO_EXTS:
            videos.append(item)
    return videos


def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent
    default_ffmpeg, default_ffprobe = load_runtime_tools(repo_root)

    parser = argparse.ArgumentParser(description="Generate timecode-burned JPG contact sheets for fast video review.")
    parser.add_argument("--input", required=True, help="Source video file or episode source directory.")
    parser.add_argument("--output", required=True, help="Output directory for JPG contact sheets.")
    parser.add_argument("--ffmpeg", default=default_ffmpeg)
    parser.add_argument("--ffprobe", default=default_ffprobe)
    parser.add_argument("--fps", type=float, default=1.0, help="Frames per second (1.0 coarse, 4.0 fine).")
    parser.add_argument("--cols", type=int, default=5)
    parser.add_argument("--rows", type=int, default=4)
    parser.add_argument("--tile-width", type=int, default=270)
    parser.add_argument("--tile-height", type=int, default=480)
    parser.add_argument("--start", type=float, default=None, help="Optional start time (seconds) for fine inspection.")
    parser.add_argument("--end", type=float, default=None, help="Optional end time (seconds) for fine inspection.")
    parser.add_argument("--quality", type=int, default=4, help="JPEG quality 2 (best) - 10 (smaller). Default 4.")
    parser.add_argument("--workers", type=int, default=4, help="Parallel FFmpeg workers.")
    args = parser.parse_args()

    in_path = Path(args.input).resolve()
    out_dir = Path(args.output).resolve()
    videos = collect_videos(in_path, DEFAULT_EXCLUDES)
    if not videos:
        print(f"No video files found in {in_path}", file=sys.stderr)
        return 1

    print(f"Generating contact sheets ({args.fps:g}fps, {args.cols}x{args.rows}) for {len(videos)} file(s) with {args.workers} worker(s)...")
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futs = {}
        for idx, vid in enumerate(videos, 1):
            sub_out = out_dir if in_path.is_file() else (out_dir / f"S{idx:02d}_{vid.stem[:8]}")
            fut = pool.submit(
                generate_sheets_for_file,
                vid, sub_out, args.ffmpeg, args.ffprobe,
                fps=args.fps, cols=args.cols, rows=args.rows,
                tile_w=args.tile_width, tile_h=args.tile_height,
                start=args.start, end=args.end, quality=args.quality,
                label=f"S{idx:02d}" if not in_path.is_file() else vid.stem[:8],
            )
            futs[fut] = vid
        for fut in concurrent.futures.as_completed(futs):
            vid = futs[fut]
            info = fut.result()
            results.append(info)
            print(f"  [OK] {info['file']} ({info['duration']}s) -> {len(info['sheets'])} sheet(s)", flush=True)

    results.sort(key=lambda x: x["file"])
    manifest = out_dir / "contact_sheets_manifest.json"
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Done. Manifest written to: {manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
