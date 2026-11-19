# 本地逐帧审片试验

`backend.frame_review` 把一段原片制作成仅供审片的低码率 MP4，生成可离线打开的 `review.html`。原片不变，代理视频和审片记录应放在本期数据目录，不提交 Git，也不上传外部服务。

普通 Python 环境下运行：

```powershell
python -m backend.frame_review --source "原片绝对路径" --output "本期资料目录\逐帧审片\某款" --start 0 --duration 20 --frame-images
```

打开输出目录的 `review.html`，正常速度连续播放；暂停后用左右方向键依次看代理视频的每一帧，用 `[`、`]` 标记起止，填写原因，下载 JSON。`--frame-images` 会生成每帧 JPEG 和时间索引；不加此参数时左右键只按平均帧率估算定位。逐帧图是压缩代理的画面，争议切点或细微走光仍须回到原片复核。

下载的 `review_notes.json` 只是带源片时间的观察笔记，默认 `pending_continuous_review`。核实笔记后可用 `python -m backend.review_notes --notes 笔记.json --ledger 原台账.json --out 新台账.json` 合并明确弃选和待判区间；有效候选不会自动进入 EDL，也不会把任何片段标成 `playback_reviewed`。逐款审片者仍须核对每个动作的完整前后状态、眼神、表情、走光、准备动作与切口，并独立更新 `events`。工具的下一步是在历史样本上验证漏检率。

本期试验页位于 11 月 19 日任务的 `03_剪辑结果/逐帧审片试验_IMG_2062/review.html`，只包含 `IMG_2062.MOV` 前 20 秒；尚未审片验收。

整期可先运行 `python -m backend.review_batch --intake "本期/分析与剪辑计划/task-intake.json" --output "本期/03_剪辑结果/逐款审片"`。它为任务清单中每条原片建立独立的正常速度代理视频与审片页；重复运行会复用匹配的代理，发现不匹配目录则停止，避免悄悄覆盖笔记。默认不导出全部帧；对需要精确切口的短窗口另用 `backend.frame_review --frame-images`。生成代理仅表示工具准备完毕，逐款播放、事件完整性、眼神和切口仍须审片者核实。

`python -m backend.source_coverage --intake ... --ledger ... --out ...` 会把原片事件、明确弃选和待判范围合并，列出每条原片尚未索引的最长空白。它不把索引覆盖解释为连续播放，更不会使整期交付门禁通过。
