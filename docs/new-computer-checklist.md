# 新电脑剪辑复现清单

本页是新 Codex 的执行入口。目标是复现**当前决策流程和验收标准**，不是声称不同模型能对未见素材作出完全相同的审美判断。

收到新一期素材后按 `docs/one-pass-task-workflow.md` 连续执行到一款可检验的充分长样片；普通归类、抽帧或可修复的工具报错不是停点。

新电脑的资料目录以 `docs/new-computer-folder-layout.md` 为准；可直接转发的接手指令见 `docs/wechat-handoff-message.md`。

## 1. Git 能带走的知识

- `AGENTS.md` 与仓库技能：强制读取规则、反馈和质量门禁。
- `config/creator-editorial-profile.json`：创作者明确规范，优先于历史推断。
- `config/task-intake.example.json`：每期衣服、类别、总览顺序、上下装和口播主题输入。
- `backend/`：清单、EDL、结构审计、证据审计、渲染和环境自检。
- `docs/feedback/`、`docs/analysis/` 与脱敏 EDL 示例：为什么选、为什么弃以及修正历史。

Git 不带视频、历史成片、转写、抽帧、预览、模型、FFmpeg、Python 环境和本机运行配置。它们必须私下复制或在新电脑安装；不能提交到 GitHub。

## 2. 首次启动

1. 在仓库根目录打开 Codex，让它先读 `AGENTS.md`。不要只打开 `backend/` 子目录。
2. 安装 Python 3.11+ 和 FFmpeg/FFprobe。复制 `config/runtime.example.json` 为 `config/runtime.local.json`，填写新电脑实际路径。
   对需要抽帧、转写和本地画面辅助的任务，在所选 Python 环境安装 `backend/requirements.txt`；依赖不兼容时按 `doctor.optional_analysis` 的缺项逐项处理，不要假定另一台电脑复制 Python 环境后即可运行。FFmpeg/FFprobe 仍需单独安装或复制兼容二进制。模型文件也不在 Git。
3. 运行 `python -m backend.doctor --config config/runtime.local.json --sources "本期/01_原素材" --task-output "本期/03_剪辑结果"`。`ready` 同时核对 Python、FFmpeg/FFprobe、至少一条原片可读，以及结果目录临时写入；它不证明连续审片能力。缺少可选分析库时仍可做基础剪辑。
   Windows 可直接运行 `scripts/check-new-computer.ps1 -Sources "本期/01_原素材" -TaskOutput "本期/03_剪辑结果"`。Python 或 FFmpeg 不在 PATH 时传 `-Python`、`-Ffmpeg`、`-Ffprobe` 的实际路径；脚本只检查，不会自动下载或上传文件。
4. 私下复制本期原素材。若要继续从历史画面/口播学习，还需私下复制有代表性的历史成片及对应原素材。保持原文件只读。
5. 复制 `config/task-intake.example.json` 到本地任务输出目录并填写，不要提交含本机绝对路径的副本。

## 3. 每期固定流程

1. 递归建档全部素材，短补录不能丢；按衣服、类别、颜色、组件和 take 分组。
2. 先确认整期总览与正文顺序，再建立可编辑 EDL。拍摄顺序不是剪辑顺序。
3. 每件总览恰好使用半身 0.6 秒和全身 0.6 秒（30fps 各18帧）；正文开头只用**一个连续精华片段**：上衣半身，套装、裙子、裤子全身。开场抱衣至扔下的动作结果要完整，优先5秒内完成，不能机械截断。
4. 正文按整体引入 → 外观/材质 → 版型/功能 → 侧背 → 精美收尾。上衣后段补全身搭配，收尾有半身和全身。默认生成充分长版：剔除废片和同义重拍后，把全部独立有效画面按逻辑排好，供创作者按真实口播做减法。普通单品80–120秒、套装90–120秒只作容量参考，不硬卡；套装仍须覆盖上下装。必要功能操作允许，撩发、无目的偏眼和无用整理不允许。
5. 对每段建立 `review_evidence`；弃选镜子检查、偏眼、走光、失败动作和不佳表情区间。正常速度连续播放，首中末抽帧不能替代验收。
6. 运行统一门禁：

```powershell
python -m backend.quality_gate --plan outputs/计划.json --scope episode --sources D:/本期原素材 --ffprobe ffprobe --review outputs/审片记录.json
```

7. 从 `config/delivery-requirements.example.json` 复制本期交付要求，列出每款容量参考和必须覆盖的穿法状态；容量超出范围只提示，不阻断。`ready: true` 只表示基础机器检查通过；整期还需运行 `backend.delivery_check` 并完成连续审片、疑点逐帧和逐切口核验。再渲染静音充分长版，由创作者按真实口播做减法。创作者未确认前不得标为最终完成。视频回传与高画质母版见 `docs/phone-transfer-and-master.md`。

## 4. 换机后能达到什么程度

补齐同样素材与工具后，新电脑可以执行当前相同的结构规则、证据约束和渲染流程；配上示例所用原素材还可复现对应时间码。未见素材的眼神、表情、美感和动作语义仍需 Codex/人工连续审片，仓库目前没有训练好的自动选段视觉模型。因此“类似水平”应由一整期陌生素材的创作者复评验证，而不是由测试通过或 FFmpeg 成功推断。

建议验收：先在新电脑对一件套装制作充分长版，确认上下装信息、顺序和画面质量；通过后再剪一整期 7–9 件。第二整期不依赖个案修正仍稳定，才说明迁移有效。
