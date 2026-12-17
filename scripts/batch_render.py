#!/usr/bin/env python3
"""Parallel batch HD renderer and optional lossless episode concatenator.

Examples:
  # Render all G*-v1.json plans in parallel (3 workers) in both raw and overcast_crisp tones, then concat:
  python scripts/batch_render.py ^
    --plans-dir "D:/ep36/04_剪辑结果_antigravity/plans" ^
    --sources "D:/ep36" ^
    --output-dir "D:/ep36/04_剪辑结果_antigravity/outputs" ^
    --tones none,overcast_crisp ^
    --workers 3 ^
    --concat-prefix "12月18号-九款正文完整静音成片"
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import subprocess
import sys
import time
from pathlib import Path

TONE_LABELS = {
    "none": "原画质",
    "overcast_crisp": "阴天提亮",
}


def load_runtime_tools(repo_root: Path) -> tuple[str, str]:
    cfg = repo_root / "config" / "runtime.local.json"
    if cfg.is_file():
        try:
            data = json.loads(cfg.read_text(encoding="utf-8"))
            return data.get("ffmpeg_path") or "ffmpeg", data.get("ffprobe_path") or "ffprobe"
        except Exception:
            pass
    return "ffmpeg", "ffprobe"


def render_one(
    repo_root: Path,
    python_exe: str,
    plan_path: Path,
    sources_dir: Path,
    out_file: Path,
    cache_dir: Path,
    ffmpeg: str,
    ffprobe: str,
    profile: str,
    tone: str,
    skip_existing: bool,
) -> tuple[str, float, float, str]:
    t0 = time.monotonic()
    if skip_existing and out_file.is_file() and out_file.stat().st_size > 100_000:
        mb = out_file.stat().st_size / 1024 / 1024
        return out_file.name, 0.0, mb, "SKIP"

    out_file.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        python_exe, "-m", "backend.render",
        "--plan", str(plan_path),
        "--sources", str(sources_dir),
        "--output", str(out_file),
        "--cache-dir", str(cache_dir),
        "--ffmpeg", ffmpeg,
        "--ffprobe", ffprobe,
        "--profile", profile,
        "--tone", tone,
    ]
    res = subprocess.run(
        cmd,
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    elapsed = time.monotonic() - t0
    if res.returncode != 0:
        err = (res.stderr or res.stdout)[-800:].strip()
        raise RuntimeError(f"Render failed for {out_file.name} (rc={res.returncode}): {err}")
    mb = out_file.stat().st_size / 1024 / 1024
    return out_file.name, elapsed, mb, "OK"


def probe_duration(ffprobe: str, media: Path) -> float:
    cmd = [
        ffprobe, "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(media),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def concat_tone_outputs(
    ffmpeg: str,
    ffprobe: str,
    ordered_files: list[Path],
    output_mp4: Path,
) -> tuple[float, float]:
    concat_list = output_mp4.parent / f".concat_{output_mp4.stem}.txt"
    lines = []
    for fp in ordered_files:
        escaped = str(fp.resolve()).replace("\\", "/").replace("'", "'\\''")
        lines.append(f"file '{escaped}'")
    concat_list.write_text("\n".join(lines) + "\n", encoding="utf-8")
    try:
        cmd = [
            ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
            "-f", "concat", "-safe", "0",
            "-i", str(concat_list),
            "-c", "copy", "-movflags", "+faststart",
            str(output_mp4),
        ]
        subprocess.run(cmd, check=True, capture_output=True, text=True, encoding="utf-8", errors="replace")
    finally:
        if concat_list.exists():
            concat_list.unlink()
    dur = probe_duration(ffprobe, output_mp4)
    mb = output_mp4.stat().st_size / 1024 / 1024
    return dur, mb


def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent
    default_ffmpeg, default_ffprobe = load_runtime_tools(repo_root)

    parser = argparse.ArgumentParser(description="Render garment EDLs in parallel using backend.render.")
    parser.add_argument("--plans-dir", required=True, help="Directory containing garment EDL .json files.")
    parser.add_argument("--glob", default="G*.json", help="Glob pattern for plans inside --plans-dir (default: G*.json).")
    parser.add_argument("--sources", required=True, help="Raw source video directory.")
    parser.add_argument("--output-dir", required=True, help="Root output directory.")
    parser.add_argument("--tones", default="none", help="Comma-separated tones, e.g. 'none' or 'none,overcast_crisp'.")
    parser.add_argument("--profile", choices=["preview", "hd"], default="hd")
    parser.add_argument("--workers", type=int, default=3, help="Concurrent FFmpeg render jobs (default: 3).")
    parser.add_argument("--ffmpeg", default=default_ffmpeg)
    parser.add_argument("--ffprobe", default=default_ffprobe)
    parser.add_argument("--no-skip-existing", action="store_true", help="Re-render even if output exists.")
    parser.add_argument("--concat-prefix", default=None, help="If set, losslessly concatenate each tone into <output-dir>/<prefix>-<tone>.mp4.")
    args = parser.parse_args()

    plans_dir = Path(args.plans_dir).resolve()
    sources_dir = Path(args.sources).resolve()
    output_dir = Path(args.output_dir).resolve()
    tones = [t.strip() for t in args.tones.split(",") if t.strip()]
    plans = sorted(plans_dir.glob(args.glob))
    if not plans:
        print(f"No plan files matching {args.glob} in {plans_dir}", file=sys.stderr)
        return 1

    jobs = []
    ordered_by_tone: dict[str, list[Path]] = {t: [] for t in tones}
    for tone in tones:
        label = TONE_LABELS.get(tone, tone)
        tone_dir = output_dir / label
        for plan_path in plans:
            out_file = tone_dir / f"{plan_path.stem}-{label}.mp4"
            cache_dir = tone_dir / "cache" / f"{plan_path.stem}_{tone}"
            ordered_by_tone[tone].append(out_file)
            jobs.append((plan_path, out_file, cache_dir, tone))

    t_all = time.monotonic()
    print(f"Starting parallel batch render: {len(plans)} plan(s) x {len(tones)} tone(s) = {len(jobs)} job(s), workers={args.workers}")
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futs = [
            pool.submit(
                render_one,
                repo_root, sys.executable, plan_path, sources_dir,
                out_file, cache_dir, args.ffmpeg, args.ffprobe,
                args.profile, tone, not args.no_skip_existing,
            )
            for plan_path, out_file, cache_dir, tone in jobs
        ]
        for fut in concurrent.futures.as_completed(futs):
            name, elapsed, mb, status = fut.result()
            print(f"  [{status}] {name} | {mb:.1f} MB | {elapsed:.1f}s", flush=True)

    print(f"All {len(jobs)} render job(s) finished in {time.monotonic() - t_all:.1f}s.")

    if args.concat_prefix:
        for tone in tones:
            label = TONE_LABELS.get(tone, tone)
            ep_out = output_dir / f"{args.concat_prefix}-{label}.mp4"
            dur, mb = concat_tone_outputs(args.ffmpeg, args.ffprobe, ordered_by_tone[tone], ep_out)
            mins = int(dur // 60)
            secs = dur % 60
            print(f"  [CONCAT] {ep_out.name} | {mins}:{secs:05.2f} ({dur:.2f}s) | {mb:.1f} MB", flush=True)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
