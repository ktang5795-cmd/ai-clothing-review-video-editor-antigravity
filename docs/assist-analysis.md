# 本地辅助分析（候选，不自动剪片）

`backend.assist_analysis` 把三个独立组件接到同一份 JSON 报告里：

1. **PySceneDetect**：从参考成片提取硬切候选时间。固定机位下的转身、蹲起通常不算“切镜头”。
2. **Auto-Editor**：若本机提供可执行文件，用 `--edit motion:threshold=0.02 --export v2` 导出运动候选，再把 v2 时间码读入报告；绝不直接使用它的剪片结果。当前电脑没有安装此 CLI 时，改用 FFmpeg 解码低分辨率帧并计算帧差，分别标记运动与低运动区间。
3. **faster-whisper**：只接受已经存在的本地模型目录，提取已发布成片中的口播及词级时间码。通过本地 FFmpeg 提取音频并传入模型，不自动联网下载，也不上传视频或音频。

每项独立返回 `ok`、`unavailable` 或 `error`；即使其中一项不可用，其他结果仍可看。报告标明 `advisory_only: true`，不写入 EDL、不覆盖视频、不自动删除“静止”镜头。低运动量可能是有效正面定姿，高运动量也可能只是走向机位、整理衣服。语音转写需要人工校对。

## 在本机运行

项目当前的 `work/pylibs` 有 PySceneDetect/OpenCV，`work/asr-libs` 有 faster-whisper，`work/model-cache` 中有一个本地 base 模型；它们都属于本地忽略目录，未提交 Git。若换电脑，需按 `backend/requirements.txt` 安装依赖并自行提供本地模型。下面从项目根目录运行，按实际路径替换 `$py`、`$ff`、`$fp` 和 `$input`：

```powershell
$py = 'C:\path\to\python.exe'
$ff = 'C:\path\to\ffmpeg.exe'
$fp = 'C:\path\to\ffprobe.exe'
$input = 'C:\path\to\历史成片.mov'
$model = 'C:\path\to\local-faster-whisper-model'

& $py -m backend.assist_analysis --input $input --kind reference `
  --output 'outputs\历史成片辅助分析.json' --ffmpeg $ff --ffprobe $fp `
  --model $model --libraries 'work\pylibs' --libraries 'work\asr-libs'
```

若只分析新拍素材的运动，不做转写：

```powershell
& $py -m backend.assist_analysis --input 'C:\path\to\素材.MOV' --kind source `
  --output 'outputs\素材辅助分析.json' --ffmpeg $ff --ffprobe $fp `
  --component motion
```

如果安装了 Auto-Editor，可额外传 `--auto-editor 'C:\path\to\auto-editor.exe'`，否则自动使用 FFmpeg 帧差。Auto-Editor v2 时间轴只解析时间和效果索引；其 `source` 路径不会被信任或用于文件操作。对同一个视频再次分析请指定新的报告名，命令不会覆盖已有报告。

下一步才是**关联**这些信号：把转写出的“腰头、侧面、背面、蹲起”等口播时间，与参考成片切点及原素材动作候选对应；再由人确认动作起止、废镜头、是否跳切或变速，最后形成有原因的 EDL。不能因为检测到了“运动”就自动保留，也不能因画面暂时静止就自动删去。
