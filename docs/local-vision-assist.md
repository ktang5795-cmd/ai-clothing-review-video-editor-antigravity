# 本地脸部关键点辅助审片

`backend.gaze_candidates` 使用本机 MediaPipe Face Landmarker 和 OpenCV 对视频逐帧测量脸部关键点。模型和 Python 包单独放在本机工具目录，不进 Git；原视频不上传。MediaPipe 的人脸关键点只能提示头部朝向和脸部可见性，无法判断侧身是在展示衣服、看镜子，还是功能演示，也不能证明眼神每一帧都合格。

试验基线：11月19号 `IMG_2062` 前20秒，600帧全部检测到脸部；以3–5秒正面展示作基线，9–13秒侧身拉衣展示被头部朝向信号识别为需复核。该段有明确衣服演示用途，**不得自动弃选**。数据和逐帧图片留在本期任务目录。

新电脑需自行安装 MediaPipe、OpenCV 并下载官方 `face_landmarker.task`，再运行：

```powershell
python -m backend.gaze_candidates --video "本地视频" --model "本地face_landmarker.task" --out "本期任务目录/face_metrics.csv"
```

运行后按已确认的正面片段建立基线，用 `attention_windows` 生成待复核窗口。所有输出均为 `measurement_only_not_reviewed` 或 `attention_only_not_rejected`，不能直接写入 `rejected_ranges`、`review_evidence: playback_reviewed`，也不能跳过逐款连续审片门禁。
