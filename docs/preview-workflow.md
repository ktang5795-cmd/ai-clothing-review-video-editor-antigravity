# 本地试剪流程

本页保留CLI/EDL技术示例，不是独立的现行剪辑规范；实际执行读[连续流程](one-pass-task-workflow.md)，判断及门禁边界读[统一手册](editorial-playbook.md)。示例抽帧数量、旧片段与输出路径均不代表本期已分析或审片通过。

本页命令中的仓库 `outputs/` 是旧案例示例；新任务的计划和视频应放数据盘同一本期任务目录，见 `docs/new-computer-folder-layout.md`。旧渲染器默认720高、CRF23，属于审片预览；手机剪映配音用的高画质母版须另行导出与核验，见 `docs/phone-transfer-and-master.md`。旧的全身开头描述不得覆盖上衣半身开头现行规则。

基础命令示例：递归扫描原片→拼图候选→可修改计划→校验→静音预览→改计划重渲染，不替代源动作台账与逐款审片。本地转写等辅助能力见[辅助分析](assist-analysis.md)，它们不自动理解美感或选段；剪映工程导出和前端能力须以实际实现为准。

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
  "playback_rate": 1.0,
  "reason": "人物状态自然，衣服正面清楚",
  "confidence": 0.7,
  "garment_id": "浅色外套",
  "timeline_section": "opening_overview"
}
```

计划中的 `source_file` 必须采用草稿 `source_catalog` 给出的相对路径。总览顺序填在 `opening_overview.garment_order`，例如 `["浅色外套", "灰色套装"]`；人工指定时设置 `order_source` 为 `user`，并为每件衣服提供对应的总览选段。正文顺序按 `decisions` 的排列或 `display_order` 指定。

`playback_rate` 默认 1.0，设成 2.0 表示选中的原素材区间以两倍速播放、输出时长减半；可填 0.25–8。它只改变视频速度，当前预览仍无源音频。不要把所有长片段机械设为 2 倍速：先对照成片确认动作起止，先剪掉等待、整理衣服和重复站姿，再只对确实需要保留的完整动作设置倍速。参考视频的时间压缩也可能由跳切造成，不能把抽帧对照直接当作精确倍速检测。问题与镜头差异持续记录在 `docs/feedback/`。

正文片段填写 `garment_kind`、`product_category`、`shot_scale` 和 `editorial_stage`。`editorial_stage` 使用 `intro`（整体引入）、`appearance_material`（外观/材质）、`fit_function`（功能/穿着效果）、`side_back`（侧背）、`beauty_ending`（精美摆拍）。需要分别覆盖的穿法结果填写 `wearing_state`，如 `folded_collar` 与 `stand_collar`；准备过程不能冒充完成状态。审计会检查元数据和阶段倒退，但程序无法凭标签验证画面内容或逐帧视线。最新创作者规范见 `config/creator-editorial-profile.json`。

```powershell
& $py -m backend.planning validate --sources $sources --plan 'outputs\计划.json' --ffprobe $ffprobe
& $py -m backend.quality_gate --plan 'outputs\计划.json' --scope episode --sources $sources --ffprobe $ffprobe --review 'outputs\审片记录.json' --reference-has-baseline
& $py -m backend.delivery_check --plan 'outputs\计划.json' --sources $sources --ffprobe $ffprobe --review 'outputs\审片记录.json' --requirements 'outputs\交付要求.json' --output 'outputs\交付检查.json'
& $py -m backend.render --sources $sources --plan 'outputs\计划.json' --output 'outputs\无口播预览.mp4' --ffmpeg $ffmpeg --ffprobe $ffprobe
# 总览反复调整时可先只渲染开头，确认姿态和节奏后再重渲染整片：
& $py -m backend.render --sources $sources --plan 'outputs\计划.json' --output 'outputs\开头校验.mp4' --ffmpeg $ffmpeg --ffprobe $ffprobe --section title --section opening_overview
# 修改计划后：
& $py -m backend.render --sources $sources --plan 'outputs\计划.json' --output 'outputs\无口播预览.mp4' --ffmpeg $ffmpeg --ffprobe $ffprobe --force
```

`交付要求.json` 从 `config/delivery-requirements.example.json` 复制。`target_seconds` 是容量参考，超出范围只写入 `duration_advisories`，不阻断交付；旧文件的 `minimum_seconds` 也只按兼容性提示处理。需要分别出现的穿法写入 `required_wearing_states`，EDL 中对应稳定结果使用相同 `wearing_state`。内部草稿可以只跑前两项；对外声称可交付前必须运行严格交付检查。

预览默认 720 高、30 fps、H.264、静音；用 `--height 1080` 可生成更高分辨率的 MP4。片段统一尺寸并保留画面比例，必要时加边。计划必须先有选段；目前不会自行从 8 套原始素材判断每件衣服、补拍用途或口播对应动作。原始文件只读，输出和缓存留在本地 `outputs/`，不会提交到 GitHub。

裤子合集试剪请在渲染前对照成片检查：开头总览独立顺序、身材基线素材是否齐全、每件衣服的站姿/腰腹/侧背/活动/真实缺点、动作是否在完整循环后切走。`quality_gate` 会合并结构与审片证据，但不能代替逐段观看；若已有参考总览顺序，可用 `--reference-overview-order '["衣服A","衣服B"]'` 传入。没有可用基线原片时保留警告，不要用已发布成片的带字幕画面冒充新素材。静音审片稿不是风格复刻的最终效果。

快切总览尤其要检查**每一段的首帧、中帧、末帧和两个相邻切口**：如果参考成片是正面完整展示，就不能仅因衣服识别正确而选侧身、掀上衣、走回机位或长时间静止的画面。先对开头做高密度抽帧并在正常速度下播放，再批准整片渲染。编码帧率正常也不代表观感顺畅。
