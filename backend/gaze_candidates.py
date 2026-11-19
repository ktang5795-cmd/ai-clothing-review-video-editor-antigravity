"""Offline face-landmark signals for review prioritization, never edit approval.

Requires a separately installed MediaPipe package and model asset. No video is sent
over the network. The output is a per-frame measurement table, not a gaze verdict.
"""
from __future__ import annotations

import argparse
import csv
import math
import statistics
import sys
from pathlib import Path


def analyze(video: Path, model: Path, output: Path, *, scale: float = .5) -> dict:
    import cv2
    import mediapipe as mp

    capture = cv2.VideoCapture(str(video))
    if not capture.isOpened():
        raise ValueError(f'无法解码视频：{video}')
    fps = capture.get(cv2.CAP_PROP_FPS)
    if not math.isfinite(fps) or fps <= 0:
        raise ValueError('视频帧率无效')
    options = mp.tasks.vision.FaceLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(model)),
        running_mode=mp.tasks.vision.RunningMode.VIDEO,
        num_faces=1,
    )
    count = missing = 0
    output.parent.mkdir(parents=True, exist_ok=True)
    try:
        with mp.tasks.vision.FaceLandmarker.create_from_options(options) as landmarker, \
                output.open('w', newline='', encoding='utf-8') as stream:
            writer = csv.DictWriter(stream, fieldnames=['frame', 'time', 'face_found',
                'eye_left_ratio', 'eye_right_ratio', 'head_yaw_proxy'])
            writer.writeheader()
            while True:
                ok, frame = capture.read()
                if not ok:
                    break
                if scale != 1:
                    frame = cv2.resize(frame, None, fx=scale, fy=scale,
                                       interpolation=cv2.INTER_AREA)
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                timestamp = round(count * 1000 / fps)
                result = landmarker.detect_for_video(image, timestamp)
                row = {'frame': count, 'time': round(count / fps, 3),
                       'face_found': bool(result.face_landmarks),
                       'eye_left_ratio': '', 'eye_right_ratio': '', 'head_yaw_proxy': ''}
                if result.face_landmarks and len(result.face_landmarks[0]) > 477:
                    points = result.face_landmarks[0]
                    def ratio(iris: int, corner_a: int, corner_b: int) -> float:
                        a, b, pupil = points[corner_a].x, points[corner_b].x, points[iris].x
                        return (pupil - min(a, b)) / max(abs(a - b), 1e-6)
                    row['eye_left_ratio'] = round(ratio(468, 33, 133), 4)
                    row['eye_right_ratio'] = round(ratio(473, 362, 263), 4)
                    left, right, nose = points[234].x, points[454].x, points[1].x
                    row['head_yaw_proxy'] = round((nose - (left + right) / 2) /
                                                  max(abs(right - left), 1e-6), 4)
                else:
                    missing += 1
                writer.writerow(row)
                count += 1
    finally:
        capture.release()
    return {'frames': count, 'face_or_iris_missing_frames': missing,
            'fps': fps, 'status': 'measurement_only_not_reviewed'}


def attention_windows(rows: list[dict], baseline_start: float, baseline_end: float,
                      *, yaw_delta: float = .12, min_seconds: float = .2) -> list[dict]:
    """Locate head-pose changes for human review; not a mirror/gaze classifier."""
    reference = [float(row['head_yaw_proxy']) for row in rows
                 if baseline_start <= float(row['time']) < baseline_end
                 and row.get('head_yaw_proxy') not in ('', None)]
    if len(reference) < 5:
        raise ValueError('正面基线至少需要五帧可用脸部关键点')
    center = statistics.median(reference)
    windows = []
    opened = None
    last = None
    for row in rows:
        t = float(row['time'])
        value = row.get('head_yaw_proxy')
        flagged = value in ('', None) or abs(float(value) - center) >= yaw_delta
        if flagged:
            if opened is None:
                opened = t
            last = t
        elif opened is not None:
            if last - opened >= min_seconds:
                windows.append({'start_time': round(opened, 3), 'end_time': round(last, 3),
                                'reason': '脸部缺失或头部朝向偏离基线，须结合动作复核',
                                'status': 'attention_only_not_rejected'})
            opened = last = None
    if opened is not None and last - opened >= min_seconds:
        windows.append({'start_time': round(opened, 3), 'end_time': round(last, 3),
                        'reason': '脸部缺失或头部朝向偏离基线，须结合动作复核',
                        'status': 'attention_only_not_rejected'})
    return windows


def main() -> None:
    parser = argparse.ArgumentParser(description='离线测量脸部关键点；不能自动验收眼神')
    parser.add_argument('--packages', type=Path, help='本机依赖目录（嵌入式 Python 使用）')
    parser.add_argument('--video', type=Path, required=True)
    parser.add_argument('--model', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--scale', type=float, default=.5)
    args = parser.parse_args()
    if args.packages:
        sys.path.insert(0, str(args.packages.resolve(strict=True)))
    if not 0 < args.scale <= 1:
        parser.error('--scale 必须在 0 与 1 之间')
    print(analyze(args.video.resolve(strict=True), args.model.resolve(strict=True),
                  args.out, scale=args.scale))


if __name__ == '__main__':
    main()
