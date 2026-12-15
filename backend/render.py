"""Render a checked EDL to a silent portrait MP4 with FFmpeg."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import tempfile
import shutil
import uuid
from dataclasses import replace
from pathlib import Path

from backend.media_probe import MediaProbeError, probe_media
from backend.planning import SECTION_ORDER, PlanError, load_plan, ordered_decisions, resolve_source, validate_plan
from backend.editorial_review import review_findings
from backend.artifacts import digest_file, digest_json, read_json, write_json, concat_manifest


class RenderError(RuntimeError):
    """A user-facing FFmpeg failure."""


def render_settings(profile='preview', height=None) -> dict:
    profiles=read_json(Path(__file__).resolve().parents[1]/'config'/'render-profiles.json')
    if profile not in profiles:
        raise RenderError('未知导出配置：'+profile)
    settings={**profiles[profile], 'profile':profile}
    if height is not None: settings['height']=height
    return settings


def cached_segment(cache: Path, key: str, encode, *, ffprobe, width, height, seconds):
    """Only complete, content-verified encoded clips can be reused after failure."""
    file=cache/(key+'.mp4');meta=cache/(key+'.json')
    if file.is_file() and meta.is_file():
        try:
            if read_json(meta).get('sha256')==digest_file(file):
                info=probe_media(file,ffprobe)
                if info.width==width and info.height==height and abs(info.duration_seconds-seconds)<.1:
                    return file,True
        except (OSError,ValueError,MediaProbeError):
            pass
    cache.mkdir(parents=True,exist_ok=True)
    tmp=cache/(key+'.'+uuid.uuid4().hex+'.partial.mp4')
    try:
        encode(tmp)
        info=probe_media(tmp,ffprobe)
        if info.width!=width or info.height!=height or abs(info.duration_seconds-seconds)>.1:
            raise RenderError('片段缓存尺寸或时长错误')
        sha=digest_file(tmp);os.replace(tmp,file);write_json(meta,{'sha256':sha,'seconds':info.duration_seconds})
    finally:
        tmp.unlink(missing_ok=True)
    return file,False


def select_render_decisions(plan, sections: set[str] | None):
    if sections is not None and not sections.issubset(SECTION_ORDER):
        raise RenderError("未知的剪辑章节")
    selected = [item for item in ordered_decisions(plan)
                if sections is None or item.timeline_section in sections]
    if not selected:
        raise RenderError("所选章节没有片段")
    return selected


TONE_FILTERS = {
    'none': '',
    # C档（通透苹果感）：锁黑场 + 轻提中亮部 S 曲线 + 微提面料纹理，配合 BT.709 标签避免阴天发灰
    'overcast_crisp': "curves=m='0/0 0.12/0.11 0.35/0.39 0.65/0.71 0.90/0.93 1/1',eq=contrast=1.03:saturation=1.03,unsharp=3:3:0.25:3:3:0.0",
}


def video_filter_chain(width: int, height: int, playback_rate: float, crop: dict | None = None, tone: str = 'none') -> str:
    """Normalize source timestamps before applying a per-decision speed change."""
    if tone not in TONE_FILTERS:
        raise RenderError('未知调色预设：' + tone)
    reframe = (f"crop={crop['width']}:{crop['height']}:{crop['x']}:{crop['y']}," if crop else '')
    tone_vf = (',' + TONE_FILTERS[tone]) if TONE_FILTERS[tone] else ''
    return (reframe + f"setpts=(PTS-STARTPTS)/{playback_rate:.6f},"
            f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30{tone_vf},format=yuv420p")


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
                height: int | None = None, force: bool = False,
                sections: set[str] | None = None, review_path: Path | None = None,
                *, profile: str = 'preview', cache_dir: Path | None = None, tone: str = 'none') -> Path:
    if tone not in TONE_FILTERS:
        raise RenderError('未知调色预设：' + tone)
    settings=render_settings(profile,height);height=settings['height']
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
    if cache_dir is not None:
        cache_dir=cache_dir.resolve()
        if not cache_dir.is_relative_to(output.parent) or cache_dir==source_root:
            raise RenderError('片段缓存必须位于本期输出目录内，不能放原片目录或其他目录')
    width = height * 9 // 16
    if width % 2:
        width += 1
    with tempfile.TemporaryDirectory(prefix="edit-preview-", dir=output.parent) as directory:
        scratch = Path(directory)
        segments = []
        source_hashes={};cache_hits=0;durations=[]
        tool=Path(shutil.which(str(ffmpeg)) or ffmpeg)
        tool_stamp=[str(tool.resolve()), tool.stat().st_size, tool.stat().st_mtime_ns] if tool.is_file() else [str(ffmpeg)]
        for number, decision in enumerate(selected, 1):
            source = resolve_source(source_root, decision.source_file)
            segment = scratch / f"segment-{number:04d}.mp4"
            vf = video_filter_chain(width, height, decision.playback_rate, decision.crop, tone=tone)
            color_flags = ["-colorspace", "bt709", "-color_trc", "bt709", "-color_primaries", "bt709", "-color_range", "tv"] if tone != 'none' else []
            def encode(destination):
                _run([str(ffmpeg), "-hide_banner", "-loglevel", "error", "-y",
                  "-ss", f"{decision.start_time:.3f}",
                  "-t", f"{decision.end_time - decision.start_time:.3f}",
                  "-i", str(source),
                  "-map", "0:v:0", "-an", "-vf", vf,
                  "-c:v", "libx264", "-preset", settings['preset'], "-crf", str(settings['crf']),
                  *color_flags,
                  "-threads", "6", "-f", "mp4", str(destination)], f"第 {number} 段编码")
            if cache_dir is not None:
                if source not in source_hashes: source_hashes[source]=digest_file(source)
                key=digest_json({'schema':1,'source':source_hashes[source],
                    'range':[decision.start_time,decision.end_time,decision.playback_rate],
                    'settings':settings,'filter':vf,'tone':tone,'tool':tool_stamp})
                segment,hit=cached_segment(cache_dir,key,encode,ffprobe=ffprobe,width=width,height=height,
                                           seconds=(decision.end_time-decision.start_time)/decision.playback_rate)
                cache_hits+=int(hit)
            else:
                encode(segment)
            segments.append(segment)
            durations.append(probe_media(segment,ffprobe).duration_seconds)
        # Escape paths for FFconcat syntax; FFmpeg still receives an argument array.
        concat = scratch / "segments.txt"
        concat.write_text(concat_manifest(segments),encoding='utf-8')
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
    from backend.revision_queue import timeline
    write_json(output.with_suffix('.render.json'),{'profile':settings,'source_plan_sha256':digest_file(plan_path),
        'output_sha256':digest_file(output),'clip_count':len(segments),'cache_hits':cache_hits,
        'timeline':timeline(replace(plan,decisions=selected),durations),
        'dimensions':[width,height],'lossless':False,'visual_approval':False})
    return output


def main() -> int:
    parser = argparse.ArgumentParser(description="按剪辑计划生成本地无口播 MP4 预览")
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--ffprobe", default="ffprobe")
    parser.add_argument("--height", type=int)
    parser.add_argument('--profile', choices=['preview','hd'], default='preview')
    parser.add_argument('--tone', choices=sorted(TONE_FILTERS), default='none',
                        help='可选阴天调色预设（默认 none 原片直出；overcast_crisp 为已确认的 C 档通透苹果感）')
    parser.add_argument('--cache-dir', type=Path)
    parser.add_argument("--force", action="store_true", help="用修改后的计划替换已有预览")
    parser.add_argument('--review', type=Path, help='动作与弃选记录；批准计划必需，草稿可仅通过抽帧检查')
    parser.add_argument("--section", action="append", choices=SECTION_ORDER,
                        help="只渲染指定章节，可重复使用；便于先检查开头总览")
    args = parser.parse_args()
    try:
        result = render_plan(args.plan, args.sources, args.output, args.ffmpeg,
                             args.ffprobe, args.height, args.force,
                            set(args.section) if args.section else None, args.review,
                            profile=args.profile, cache_dir=args.cache_dir, tone=args.tone)
    except (PlanError, RenderError) as exc:
        parser.error(str(exc))
    print(f"预览已生成：{result}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
