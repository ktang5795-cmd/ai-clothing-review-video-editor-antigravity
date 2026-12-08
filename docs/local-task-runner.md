# 可续跑的本地剪辑执行器

判断入口仍是[现行手册](editorial-playbook.md)，执行顺序仍是[连续流程](one-pass-task-workflow.md)。本页说明程序如何承接真实分析，不另立剪辑规则。它不识别动作、不生成视觉结论、不调用外部 API。

## 从素材目录开始

新电脑先按[环境检查](new-computer-checklist.md)配置 Python、FFmpeg/FFprobe。标准 Python 可用 `python -m backend.task_workflow`；Windows 嵌入式 Python 用以下脚本入口，避免解释器找不到仓库模块：

```powershell
python scripts/edit-task.py init --task "D:\服装测评视频资料\待剪任务\本期\03_剪辑结果\task.json" --sources "D:\服装测评视频资料\待剪任务\本期\01_原素材" --output "D:\服装测评视频资料\待剪任务\本期\03_剪辑结果"
python scripts/edit-task.py check --task "D:\服装测评视频资料\待剪任务\本期\03_剪辑结果\task.json"
python scripts/edit-task.py run --task "D:\服装测评视频资料\待剪任务\本期\03_剪辑结果\task.json"
python scripts/edit-task.py status --task "D:\服装测评视频资料\待剪任务\本期\03_剪辑结果\task.json"
```

`init` 记录全部原片的内容 SHA256，排除本期输出目录，不覆盖已有任务。Codex随后完成真实清点、归组、一次确认顺序、源动作观察及EDL，填写任务文件，结构见 [task-workflow.example.json](../config/task-workflow.example.json)。这不是让用户逐款填表。分析仍需 Codex执行，程序不能从空白任务自动看懂素材。

`init/check/run`经`backend.rule_context`准备本地`reports/rules-context.json`：列出读取顺序、源事件/EDL/逐款/整期各节点应查的R章节及规则内容SHA256。若不存在应用记录，会按示例创建`rule-application.json`，也可在任务用`rule_application`指定输出目录内的既有JSON。它保持空白待填、未审片状态；已有观察记录不自动覆盖。若应用表的规则快照与当前文件不同，在`task-state.json`的`editorial_reminders`及入口报告提示核对，不能把旧观察静默套用。

规则内容指纹还纳入逐款输出/复查绑定，覆盖任务流程、技能、手册/摘要、案例、模板及相关检查代码。修改这些文件后需核对受影响判断，编码片段缓存仍按实际渲染条件复用。该模块只准备导航、快照和提醒，未自动读取/应用所有文字语义、判断画面或解除任何门禁；Codex仍须据本期原片填写真实应用及复查。

`check`检查已有资料，缺源台账、未归组或未登记时间、缺讲解主题会给出下一动作。`run`逐款检查并编码；某款失败会登记并继续独立款式。成功片段缓存保留，下次用同一命令续跑。不会把生成截图、编码成功或标签完整当成审片通过。

先首款样片时使用 `run --garment G01`，其他款只做已有资料检查；已明确继续整期时不加该参数。唯一阻断为待连续审片的单款草稿，可按既有规则生成内部诊断样片，不必为普通首款预览再次询问；这不解除整期门禁或其他缺项。

## 源动作与容量

新执行器用 V2 台账，见 [字段示例](../config/source-action-ledger.example.json)。每个独立源事件先记录商品、主题、部件、目的、动作、前后状态、实际观察方式、是否必须及必要结果区间；弃选与待判仍单独列出。所有归组原片需有台账覆盖；覆盖统计不证明视觉理解正确。

EDL增加可选 `topic_id`、`action_phase`、`start_state`、`end_state`。阶段可选 `operation/result/demonstration/beauty`。V2台账对应的正文片段需要主题、阶段和源事件引用：

- `review_evidence.event_ids` 仍表示该片段**完整覆盖**所声称的源动作，兼容旧检查。
- `review_evidence.source_event_ids` 表示片段来自某个源事件，可引用其中部分；检查来源相交、商品和主题是否一致。必需源事件仍按所有同款引用片段的并集核对全范围及结果，不能借部分引用绕过完整性。
- 未选候选保留；容量报告分别给出讲解时长、独立候选源时长、已选/部分选/未选事件、缺少的必需主题。主题ID须来自源观察，不能靠长摆拍或任意标签凑齐。
- 全部事件均非必需会提示核查，不自动把所有动作设为必须。确实没有关键动作时记录事实，不能为了通过检查编事件。

旧EDL和台账可继续使用原命令。不能把旧台账无观察地批量补字段冒充 V2；新执行器会明确要求补证。

## 本期范围与高清

取消开场/总览/身材展示时，在本期任务写：

```json
{"episode_scope":{"title":false,"opening_overview":false,"baseline":false,"reason":"本期用户明确只做正文"}}
```

执行器把范围传入整期EDL；`quality_gate` 和 `delivery_check` 读取同一范围。缺正文动作、片尾景别、废镜和未连续审片仍照常报告。关闭的模块却出现在EDL中也会阻断，不能用取消总览关闭其他检查。

素材目录中仍有本期明确取消模块的专用原片时，在任务中单独登记，例如 `"scope_excluded_sources":[{"source_file":"intro.mov","module":"title","reason":"已核对为报期数，本期只做正文"}]`。只支持本期已明确关闭的 `title/opening_overview/baseline`，不能同时归入商品、重复或指向缺失文件。覆盖报告保留这些文件及实际未索引秒数，另列范围外时长；`total_unindexed_seconds`仅汇总本期范围内空白。排除开场不代表画面已审，也不能用来隐藏正文商品。

导出配置统一在 [render-profiles.json](../config/render-profiles.json)：`preview`高度720/CRF23；`hd`为1080×1920/CRF16。任务执行器默认`hd`；旧 `backend.render` 默认`preview`保持兼容，可显式 `--profile hd --cache-dir 本期输出下的缓存目录`。高清是有损重编码，不是数学无损；升尺寸不恢复低清细节，HDR/特殊色彩仍须另外核对。

显式 `lossless_1080` 配置为1080×1920、H.264 CRF0，仅指编码器对输入像素无损，不是原文件字节保留。当前渲染仍规范化30fps与yuv420p，缩放、位深或时钟变化不属于无损承诺；使用前核对原片参数，并以解码帧哈希对比同一选段经过相同滤镜的参考。此配置可产生High 4:4:4 Predictive码流，FFmpeg可解码不表示常用播放器或手机剪映支持。无损版用于归档，不应作为唯一可播放交付；同时提供从同一原片EDL导出的通用`hd`高清有损版，并记录实际播放验证状态。修兼容性不改镜头或时长，不以降低分辨率作为默认办法。

缓存以原片内容、源区间、倍速、滤镜、导出设置和工具标识计算键，复用时核对缓存内容哈希、尺寸和时长。只修改一段时，其余片段编码可复用；高清成片仍从原片选择，不从历史参考成片取画面。源文件变化会要求重新分析，规则、计划或台账变化使对应审片绑定失效。

## 实际输出复查与修改

每款导出后，Codex检查实际视频，将真实结果写到任务指定的 `output_review`。记录至少为：

```json
{"input_sha256":"来自task-state.json该款字段","output_sha256":"来自该款video_sha256","method":"sampled","observation":"写明实际看了什么、发现什么及没做什么","issues":[{"output_range":[12.0,13.2],"reason":"具体问题与影响"}]}
```

`method`只允许据实填`sampled`或`playback_reviewed`。没有检查不能填空问题列表冒充通过。生成后的 `.render.json`记录各片段实际编码时长和输出到源区间映射；`reports/*-revision-queue.json`把问题映射到源区间、倍速及受影响切口，供Codex修改。程序不自动删除疑点、自动解决问题或把侧身/碰头发一刀切当废镜。修订留新计划；旧输出和历史保留，新输出需新复查。

全部独立单款视频、实际复查记录、源覆盖与门禁齐备后才拼整期；先拼后拆不能追认。`reports/episode-delivery.json`保留原始检查结果。整期会完整解码，然后仍要求复查跨款连接与首尾；整期复查文件同样绑定 `task-state.json`里 `episode.input_sha256`和`episode.sha256`。输出页 `index.html`可查看各款、整期和待办，不表示已有人连续看过。

当期明确允许诊断稿时，Codex可记录 `diagnostic_permission`，包含本期`task_id`、明确指示`reason`、`allowed_findings`。只允许精确列出的 `playback_pending/ending_half_body_missing/ending_full_body_missing`；不会放行弃选、未知动作、漏必需结果或漏商品。默认无许可，旧期许可不能复用。获准生成仍保留 `ready:false` 和未解决项；输出复查不能自动升级源片或EDL审片状态。

## 复盘与验证

复盘继续按[三方学习流程](feedback-learning-workflow.md)。小范围实际反馈需另存本地正反例集：既有废镜，也有应保留的功能动作；开发用`tuning`与陌生验证用`holdout`分开。`backend.review_benchmark.evaluate`或CLI `--cases --predictions --out`接收已有人工/模型观察，报告漏检废镜秒数和误报有效画面秒数；未测试案例单列，不算零问题。该工具不自动预测，不证明动作理解已训练成功。

换机续剪复制完整任务目录，只修改本机原片/输出绝对路径，并保留相对计划、源文件名、记录与缓存。重新配置工具、运行doctor和`check`。完整迁移的输出可在哈希核对后复用；需要重编码时，工具身份变化会使旧片段缓存失效。任务记录和媒体不进Git。

验证命令：`python scripts/run-tests.py`。嵌入式Python的第三方依赖不在搜索路径时可加 `--library-path 实际依赖目录`。合成媒体测试检查中断恢复、局部重编码、审片失效、逐款后拼接和高清参数；它们不证明真实服装画面质量。
