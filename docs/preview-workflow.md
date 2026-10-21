# 本地试剪流程

当前命令行流程：递归扫描原始素材 → 多点拼图人工查看 → 创建可修改计划 → 校验时间码 → 生成静音预览 → 修改计划重渲染。没有自动审美排序、语音转写和剪映工程文件导出。`frontend/` 目前是占位。

使用 Codex 自带的 Python 或系统安装的 Python 3.11+。在仓库根目录运行，下例 PowerShell 中请替换路径：

```powershell
$py = 'C:\path\to\python.exe'
$ffmpeg = 'C:\path\to\ffmpeg.exe'
$ffprobe = 'C:\path\to\ffprobe.exe'
$sources = 'D:\本次素材'
$reference = 'D:\历史成片.mov' # 可选；只处理本次素材时省略 --reference

& $py -m backend.inventory --reference $reference --sources $sources --ffprobe $ffprobe --output 'outputs\素材清单.json'
& $py -m backend.contact_sheet --reference $reference --sources $sources --ffmpeg $ffmpeg --ffprobe $ffprobe --output 'outputs\抽样.jpg' --source-samples 5
& $py -m backend.planning init --sources $sources --task-id '试剪01' --plan 'outputs\计划.json' --ffprobe $ffprobe
```

`抽样_sources.json` 中的 `index` 对应拼图上的编号。每段默认从全片均匀取五帧；短补拍也会看到后半段。请在 `计划.json` 的 `decisions` 填写片段，可加入总览和正文：

```json
{
  "source_id": "source-001",
  "source_file": "25号/原文件名.mov",
  "start_time": 4.0,
  "end_time": 6.5,
  "reason": "人物状态自然，衣服正面清楚",
  "confidence": 0.7,
  "garment_id": "浅色外套",
  "timeline_section": "opening_overview"
}
```

计划中的 `source_file` 必须采用草稿 `source_catalog` 给出的相对路径。总览顺序填在 `opening_overview.garment_order`，例如 `["浅色外套", "灰色套装"]`；人工指定时设置 `order_source` 为 `user`，并为每件衣服提供对应的总览选段。正文顺序按 `decisions` 的排列或 `display_order` 指定。

```powershell
& $py -m backend.planning validate --sources $sources --plan 'outputs\计划.json' --ffprobe $ffprobe
& $py -m backend.render --sources $sources --plan 'outputs\计划.json' --output 'outputs\无口播预览.mp4' --ffmpeg $ffmpeg --ffprobe $ffprobe
# 修改计划后：
& $py -m backend.render --sources $sources --plan 'outputs\计划.json' --output 'outputs\无口播预览.mp4' --ffmpeg $ffmpeg --ffprobe $ffprobe --force
```

预览默认 720 高、30 fps、H.264、静音；用 `--height 1080` 可生成更高分辨率的 MP4。片段统一尺寸并保留画面比例，必要时加边。计划必须先有选段；目前不会自行从 8 套原始素材判断每件衣服、补拍用途或口播对应动作。原始文件只读，输出和缓存留在本地 `outputs/`，不会提交到 GitHub。
