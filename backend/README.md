# 后端边界

后端将使用 Python 实现本地 API 与作业服务。模块职责如下：

- `media/`：安全调用 ffprobe 并读取时长、分辨率、帧率、音视频流。
- `analysis/`：参考风格、镜头、转写、字幕和重点内容的可替换分析适配器。
- `planning/`：生成、校验和更新 EDL。
- `rendering/`：安全调用 ffmpeg 生成预览与最终成片。
- `tasks/`：独立任务目录和输入文件只读保护。

当前已实现的可执行能力：

- `task_workflow.py`：本地任务状态、源内容变化检查、逐款续跑、实际输出复查绑定及整期拼接；见[完整使用说明](../docs/local-task-runner.md)。
- `action_coverage.py` / `revision_queue.py`：源商品/主题/必要结果覆盖、容量差异，以及输出问题到原片区间和相邻切口的映射；不是视觉识别器。
- `review_benchmark.py`：对已有本地正反例预测统计漏检、误报与未测试项，区分开发和留出验证。

- `media_probe.py`：以参数数组安全调用 ffprobe，读取时长、画幅、帧率和音频信息。
- `inventory.py`：递归生成只读素材清单，保留相对路径，并逐文件记录明确错误。
- `contact_sheet.py`：每段素材多时间点抽样，附 JSON 索引，供人工核对衣服与补录片段。
- `planning.py`：创建草稿并校验可编辑 EDL，包括来源、时间码、原因和人工总览顺序。
- `render.py`：根据通过校验的 EDL 安全调用 FFmpeg，生成竖屏静音预览；支持修改计划后重渲染。
- `assist_analysis.py`：本地参考切点、运动候选和口播时间轴；缺依赖时分别报告，输出仅为建议，不自动选片。命令与限制见 `docs/assist-analysis.md`。

示例：

```powershell
python -m backend.inventory --reference "D:\历史成片\25号.mov" --sources "D:\素材\25号" --ffprobe "D:\ffmpeg\bin\ffprobe.exe"
```

风格规则仍以分析结果的版本化配置保存，不会因为一个案例就写死。当前选段仍需人工填写；剪辑预览命令见 `docs/preview-workflow.md`。

日期配对是未验证线索；短源文件不会因时长而被排除。多次拍摄和跨日期素材的进一步画面匹配仍待实现。

