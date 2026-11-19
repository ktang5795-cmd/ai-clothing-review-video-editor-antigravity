"""Prepare local normal-speed review proxies for every source in a task."""
from __future__ import annotations

import argparse
import html
import json
from pathlib import Path

from backend.frame_review import prepare, probe
from backend.runtime_config import configured_tools


def source_names(intake: dict) -> list[str]:
    names = []
    for garment in intake.get('garments', []):
        names.extend(garment.get('source_hints', []))
    if intake.get('opening_source'):
        names.append(intake['opening_source'])
    if len(names) != len(set(names)):
        raise ValueError('任务中有重复原片归组')
    if not names:
        raise ValueError('任务没有原片')
    if any(Path(name).name != name or Path(name).suffix.lower() not in ('.mov', '.mp4', '.m4v')
           for name in names):
        raise ValueError('原片名称必须是目录内的视频文件名')
    return names


def batch_prepare(intake: dict, output: Path, *, ffmpeg: str, ffprobe: str,
                  frame_images: bool = False) -> dict:
    source_root = Path(intake['source_root']).resolve(strict=True)
    if not source_root.is_dir():
        raise ValueError('原片目录无效')
    output.mkdir(parents=True, exist_ok=True)
    results = []
    for name in source_names(intake):
        source = (source_root / name).resolve(strict=True)
        if source.parent != source_root or not source.is_file():
            raise ValueError(f'原片不在任务目录内：{name}')
        destination = output / source.stem
        metadata_file = destination / 'review_metadata.json'
        proxy = destination / 'review_proxy.mp4'
        page = destination / 'review.html'
        fps, duration = probe(source, ffprobe)
        existing = None
        if metadata_file.is_file():
            existing = json.loads(metadata_file.read_text(encoding='utf-8'))
        if existing and proxy.is_file() and page.is_file() and \
                existing.get('source_file') == str(source) and \
                abs(existing.get('duration', -1) - duration) < .05 and \
                (not frame_images or (destination / 'frames').is_dir()):
            status = 'existing'
        elif destination.exists() and any(destination.iterdir()):
            raise ValueError(f'审片目录已有不匹配内容，须人工核查：{destination}')
        else:
            prepare(source, destination, ffmpeg=ffmpeg, ffprobe=ffprobe,
                    frame_images=frame_images)
            status = 'prepared'
        results.append({'source_file': name, 'seconds': round(duration, 3),
                        'fps': round(fps, 3), 'page': str(page), 'status': status,
                        'review_status': 'unreviewed'})
    manifest = {'status': 'proxies_prepared_not_reviewed', 'sources': results}
    (output / 'review_batch_manifest.json').write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    links = '\n'.join(f'<li><a href="{html.escape(Path(row["page"]).parent.name, quote=True)}/review.html">'
                      f'{html.escape(row["source_file"])}</a> · {row["seconds"]:.1f} 秒 · 未审片</li>'
                      for row in results)
    (output / 'index.html').write_text(
        '<!doctype html><html lang="zh-CN"><meta charset="utf-8">'
        '<title>逐款本地审片</title><style>body{font:18px system-ui;max-width:850px;'
        'margin:40px auto;line-height:1.8}li{margin:8px 0}</style>'
        '<h1>逐款本地审片</h1><p>代理视频仅用于正常速度播放和记录；'
        '此清单不代表任何一款已经通过画面验收。</p><ol>' + links + '</ol></html>',
        encoding='utf-8')
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description='批量生成本地审片页；不会自动验收')
    parser.add_argument('--intake', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--frame-images', action='store_true',
                        help='额外导出全部帧，可能占用数 GB，默认不启用')
    args = parser.parse_args()
    tools = configured_tools()
    if not tools['ffmpeg'] or not tools['ffprobe']:
        parser.error('找不到 ffmpeg 或 ffprobe')
    report = batch_prepare(json.loads(args.intake.read_text(encoding='utf-8')),
                           args.output, ffmpeg=tools['ffmpeg'], ffprobe=tools['ffprobe'],
                           frame_images=args.frame_images)
    print(json.dumps({'status': report['status'], 'count': len(report['sources']),
                      'output': str(args.output)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
