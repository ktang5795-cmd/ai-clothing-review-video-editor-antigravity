# 后端边界

后端将使用 Python 实现本地 API 与作业服务。模块职责如下：

- `media/`：安全调用 ffprobe 并读取时长、分辨率、帧率、音视频流。
- `analysis/`：参考风格、镜头、转写、字幕和重点内容的可替换分析适配器。
- `planning/`：生成、校验和更新 EDL。
- `rendering/`：安全调用 ffmpeg 生成预览与最终成片。
- `tasks/`：独立任务目录和输入文件只读保护。

当前已实现第一块可执行能力：

- `media_probe.py`：以参数数组安全调用 ffprobe，读取时长、画幅、帧率和音频信息。
- `inventory.py`：按“成片日期 ↔ 同日期素材目录”生成只读媒体清单，并逐文件记录明确错误。
- `contact_sheet.py`：在本地抽样生成成片和素材画面拼图，供人工核对衣服与补录片段。

示例：

```powershell
python -m backend.inventory --reference "D:\历史成片\25号.mov" --sources "D:\素材\25号" --ffprobe "D:\ffmpeg\bin\ffprobe.exe"
```

风格规则仍以分析结果的版本化配置保存，不会因为一个案例就写死。

日期配对是未验证线索；短源文件不会因时长而被排除。多次拍摄和跨日期素材的进一步画面匹配仍待实现。

