# 换电脑继续剪辑

本页保留早期能力记录；实际换机步骤以 `docs/new-computer-checklist.md` 和 `docs/local-capability-transfer.md` 为准，现行剪辑判断以 `docs/editorial-playbook.md` 为准。下文旧“单段全身开头”等审计描述不适用于上衣：当前程序已按明确品类检查景别标签，但不能验证实际画面是否对应标签。手机原片与配音母版流程见 `docs/phone-transfer-and-master.md`。

## 仓库能带走什么

仓库保存程序、可编辑计划格式、创作者明确给出的剪辑规范、问题复盘和测试。根目录 `AGENTS.md` 会要求新的 Codex 使用 `.agents/skills/clothing-review-video-editor/SKILL.md`，再读取 `config/creator-editorial-profile.json` 和最新反馈。姜黄套装 v3 的失败镜头及纠正见 `docs/feedback/姜黄套装v3_创作者复评与问题复现.md`，v4 的结构通过与时长问题见 `docs/feedback/姜黄套装v4_重剪记录.md`。这些是供下一次剪辑执行的知识，不等于已经训练完成的自动模型。

`editorial_stage` 可以在每条正文 EDL 中填写 `intro`、`appearance_material`、`fit_function`、`side_back`、`beauty_ending`。`python -m backend.plan_audit --plan <计划.json>` 会提示同一件衣服的讲解阶段倒退，例如功能讲解后又插面料，或摆拍后重新讲解。它只验证人工标注的顺序，不能判断画面是否真的对应标签。

## 新电脑需要重新准备

1. 克隆仓库，安装 Python 3.11+ 与 FFmpeg/FFprobe，按需安装 `backend/requirements.txt`；将实际可执行文件路径填入本机 `config/runtime.local.json`，运行 `python -m backend.doctor --config config/runtime.local.json`。逐步清单见 `docs/new-computer-checklist.md`。
2. 将原始素材和参考成片从本地硬盘或其他私有存储复制到新电脑。Git 不含视频、音频、转写、模型、样片和任务输出；切勿把用户素材提交到 GitHub。
3. 对新素材重新生成素材清单和本次 EDL。旧姜黄套装 v3 的专用脚本和输出计划位于本机被忽略的 `work/`、`outputs/`，从 Git 克隆无法得到，也不应把失败选段直接用于新素材。姜黄套装 v4 的文字计划和审片记录已另存于 `docs/examples/ginger-outfit-v4/`；配上相同原素材可复现该单品选段。
4. 对候选片段连续审看：普通正面画面逐帧检查偏眼、表情、走光、整理衣服和切口动作；先确认讲解主题分组，再渲染静音预览，按实际口播时间复核。抽帧和结构检查不能证明“零偏眼帧”。

不需要把本机 Python 环境、FFmpeg 压缩包、缓存或 `runtime.local.json` 上传到 Git；新电脑重新安装和配置即可。若还要继续从历史成片学习新的视觉或口播规律，历史成片及相应原素材需要通过私人存储另行复制，因为 Git 中只有已经提炼出的文字规则，没有视频画面和音轨。

## 当前可复现程度

新电脑在补齐工具和素材后，可运行素材清单、建立/编辑 EDL、统一质量门禁、FFmpeg 静音预览与重新渲染。质量门禁会检查总览半身/全身、单品或套装时长、套装上下装覆盖、正文阶段、单段全身开头、精美收尾和审片证据。配上**同一原素材**，还可用仓库中的 v4 示例复现该套装的选段。它**尚不能仅凭丢入新素材就自动得到这次约 80% 的样片效果**：姜黄套装片段是人工审片选出的，计划没有可移植的自动选段模型；创作者的最新零偏眼帧和讲解语义要求还需要人工逐段复核。约 80% 是创作者对特定 v3 样片的主观评价，不是系统在新素材上的稳定成功率。

姜黄套装 v4 已按整体引入→外观/材质→功能/穿着效果→侧背→精美摆拍重剪并导出静音预览。下一步由创作者对 v4 做原速播放与口播默念验收，标出仍不合格的具体秒数。该版通过后，再尝试另一套衣服，记录哪些规则能迁移。
