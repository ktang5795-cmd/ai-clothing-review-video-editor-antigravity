# 本机能力与换机资料清单

## 已在 Git 的通用能力

`backend/media_probe.py`、`inventory.py` 读取媒体并递归建档；`contact_sheet.py` 抽帧与拼图；`assist_analysis.py` 提供参考切点、运动候选和本地口播转写；`planning.py` 创建/校验 EDL；`plan_audit.py` 与 `editorial_review.py` 检查结构和观察记录；`quality_gate.py` 汇总门禁；`render.py` 支持片段重排、变速、统一画幅和静音输出；`doctor.py` 检查基础环境。

规则入口为 `docs/editorial-playbook.md`、`config/creator-editorial-profile.json` 和仓库 skill。历史反馈、参考分析、姜黄套装 v4 文字 EDL 和审片记录已在 docs。v4 是仍有开头与时长问题的回归案例，不能直接当合格模板。

## 本机额外资料：私下复制或重建

| 本机位置（相对仓库，除注明外） | 用途 | 换机处理 |
| --- | --- | --- |
| 桌面/服装测评视频素材 | 原素材及参考成片 | 必须私下传输本期原素材；保留目录结构与文件名。继续视觉学习时带上对应成片 |
| outputs/ | 旧预览、具体任务计划、源时间观察、抽帧和转写 | 要续剪旧任务时复制该任务目录；只开新任务可不带全部缓存 |
| work/model-cache/models--Systran--faster-whisper-base | 本地语音模型缓存 | 用于转写参考成片。复制完整模型文件，检查符号链接目标；在新机器指定实际模型目录，或另行安装同模型 |
| work/pylibs、work/asr-libs、work/av18 | 分开放置的分析依赖 | 新机按 requirements 安装适合其 Python 的版本，不盲目复制二进制库 |
| work/ffmpeg-tools | FFmpeg/FFprobe 9.0.2 | 新机安装或私下复制兼容工具，并重新填写路径 |
| config/runtime.local.json | 本机工具配置 | 新机重建；doctor 读取配置，其他命令仍需按自身参数传入工具路径 |

## 旧 work 脚本如何处理

已抽查 `task4_yellow_v4.py`：它写死旧 60.3 秒选段和三段 intro，已知不满足最新规则。不要把它作为新任务生成器。对应计划已在 Git 示例中保存。

`gaze_dense.py` 使用特定案例的裁脸坐标和源时间，只是抽帧辅助，不能检测整段眼神。新任务应使用通用抽帧能力并按当前构图设置观察区域，最后连续审片。

`reference_match_probe.py` 是低分辨率灰度最近邻粗匹配实验。相似背景可能误匹配，没有可靠动作语义或倍速判定，不能让其输出自动进入 EDL。旧脚本可随本地任务备份保留，不作为已验证通用能力发布。

其他 work 脚本仍属于案例实验，未逐一完成通用化审核。本次没有把所有本地脚本冒充可迁移产品能力。真正需要恢复某个旧任务时，私下备份 work 与该任务 outputs，并先检查脚本中的绝对路径、旧规则和依赖。

## 接手后的第一条指令

在仓库根目录打开 Codex，发送：

> 请先读 AGENTS.md、仓库服装剪辑 skill、docs/editorial-playbook.md、config/creator-editorial-profile.json、docs/local-capability-transfer.md 和最新反馈。检查本机 Python/FFmpeg 和所需本地分析库。我的新素材目录是【填写】，参考成片目录是【填写或无】。沿用创作者现行逻辑，从原素材建档、分款、候选/弃选记录和 EDL 开始，先做一件样片再扩展整期。重点检查单品开头单段全身、主题连续、套装90–120秒、上下装覆盖、零偏眼与精美结尾；逐段报告实际验证状态。

Git 携带程序和知识，不携带这个聊天的隐含判断或训练后的视觉模型。新电脑的模型、工具、原素材、连续审片能力都影响结果；迁移验收必须用新素材样片与整期创作者复评完成。
