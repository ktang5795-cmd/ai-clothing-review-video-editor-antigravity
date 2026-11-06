# 姜黄套装 v4 选段示例

这是单件套装的静音审片计划，不是整期服装合集。`plan.json` 记录 15 个从原始 `IMG_1587.MOV` 选出的区间、顺序、原因、讲解阶段和上下装归属；`review.json` 记录暂时弃选的区间。仓库不含该原视频或预览 MP4。

创作者第一轮复评认为主要画面与讲解顺序可以，但 60.3 秒太短；第二轮查看前 6 秒后指出半身→全身→半身的景别切换生硬。此计划保留为“中间结构接近通过、套装时长与开头钩子未通过”的案例。运行 `backend.plan_audit` 应至少得到 `outfit_set_too_short` 和 `fragmented_garment_intro`。下一版需补充有效上下装讲解至 90–120 秒，并把三个 `intro` 替换为一个连续全身精华片段。

新电脑克隆仓库后，将**相同的原始** `IMG_1587.MOV` 放在一个私有目录，并安装 Python、FFmpeg 和 FFprobe。下例从仓库根目录运行，先替换本机路径：

```powershell
$py = 'C:\path\to\python.exe'
$ffmpeg = 'C:\path\to\ffmpeg.exe'
$ffprobe = 'C:\path\to\ffprobe.exe'
$sources = 'D:\私人素材\姜黄套装'
& $py -m backend.render --sources $sources --plan 'docs\examples\ginger-outfit-v4\plan.json' --review 'docs\examples\ginger-outfit-v4\review.json' --output 'outputs\姜黄套装_v4.mp4' --ffmpeg $ffmpeg --ffprobe $ffprobe --height 1920
```

这能复现**此原素材的选段与顺序**；不同 FFmpeg 版本可能使编码后的字节和极少数边界帧不同。`review_evidence.status` 仍为 `sampled`，创作者尚未验收，也没有逐帧证明零偏眼。换成新素材时，这份计划不能自动找到对应镜头。
