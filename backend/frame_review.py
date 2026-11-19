"""Prepare an offline, frame-step review page for one raw video.

The exported notes are observations, never proof of playback review by themselves.
"""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

from backend.runtime_config import configured_tools


def probe(source: Path, ffprobe: str) -> tuple[float, float]:
    result = subprocess.run(
        [ffprobe, '-v', 'error', '-select_streams', 'v:0', '-show_entries',
         'stream=avg_frame_rate,duration', '-show_entries', 'format=duration',
         '-of', 'json', str(source)], capture_output=True, text=True, check=True,
    )
    data = json.loads(result.stdout)
    stream = data['streams'][0]
    numerator, denominator = (float(x) for x in stream['avg_frame_rate'].split('/'))
    fps = numerator / denominator
    duration = float(stream.get('duration') or data['format']['duration'])
    if fps <= 0 or duration <= 0:
        raise ValueError('视频帧率或时长无效')
    return fps, duration


def prepare(source: Path, output: Path, *, ffmpeg: str, ffprobe: str,
            start: float = 0, duration: float | None = None,
            frame_images: bool = False) -> Path:
    source = source.resolve(strict=True)
    if not source.is_file():
        raise ValueError('素材不是文件')
    fps, total = probe(source, ffprobe)
    if start < 0 or start >= total:
        raise ValueError('起点超出素材时长')
    span = min(duration if duration is not None else total - start, total - start)
    if span <= 0:
        raise ValueError('审片时长必须大于零')
    output.mkdir(parents=True, exist_ok=True)
    proxy = output / 'review_proxy.mp4'
    # Preserve source timestamps separately; the proxy is only for visual review.
    command = [ffmpeg, '-hide_banner', '-loglevel', 'error', '-y', '-ss', str(start),
               '-i', str(source), '-t', str(span), '-an', '-vf',
               'scale=720:-2:flags=lanczos', '-c:v', 'libx264', '-preset', 'veryfast',
               '-crf', '27', '-pix_fmt', 'yuv420p', '-fps_mode', 'passthrough',
               '-movflags', '+faststart', str(proxy)]
    subprocess.run(command, check=True, capture_output=True, text=True)
    metadata = {'source_file': str(source), 'source_start': start,
                'duration': span, 'source_fps': fps, 'proxy_file': proxy.name,
                'review_status': 'unreviewed'}
    if frame_images:
        frames = output / 'frames'
        frames.mkdir(exist_ok=True)
        subprocess.run([ffmpeg, '-hide_banner', '-loglevel', 'error', '-y',
                        '-i', str(proxy), '-q:v', '4', '-fps_mode', 'passthrough',
                        str(frames / '%06d.jpg')], check=True, capture_output=True, text=True)
        scan = subprocess.run([ffprobe, '-v', 'error', '-select_streams', 'v:0',
                               '-show_entries', 'frame=best_effort_timestamp_time',
                               '-of', 'json', str(proxy)], check=True, capture_output=True, text=True)
        frame_times = [float(frame['best_effort_timestamp_time'])
                       for frame in json.loads(scan.stdout)['frames']]
        if len(frame_times) != len(list(frames.glob('*.jpg'))):
            raise ValueError('代理视频逐帧图片数量与时间索引不一致')
        metadata['frame_times'] = frame_times
    (output / 'review_metadata.json').write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding='utf-8')
    html = (Path(__file__).resolve().parents[1] / 'frontend' / 'frame_review.html').read_text(encoding='utf-8')
    safe_metadata = json.dumps(metadata, ensure_ascii=False).replace('<', '\\u003c')
    html = html.replace('/*REVIEW_METADATA*/', safe_metadata)
    page = output / 'review.html'
    page.write_text(html, encoding='utf-8')
    return page


def main() -> None:
    parser = argparse.ArgumentParser(description='本地逐帧审片页；不会自动通过画面验收')
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--start', type=float, default=0)
    parser.add_argument('--duration', type=float)
    parser.add_argument('--frame-images', action='store_true',
                        help='额外解出代理视频每一帧，供暂停后精确查看（占用更多磁盘）')
    args = parser.parse_args()
    tools = configured_tools()
    if not tools['ffmpeg'] or not tools['ffprobe']:
        parser.error('找不到 ffmpeg 或 ffprobe，请检查 config/runtime.local.json')
    page = prepare(args.source, args.output, ffmpeg=tools['ffmpeg'],
                   ffprobe=tools['ffprobe'], start=args.start, duration=args.duration,
                   frame_images=args.frame_images)
    print(page)


if __name__ == '__main__':
    main()
