# AI 服装测评剪辑项目规则

处理本仓库中的素材分析、剪辑计划、预览生成、反馈复盘或规则更新时，必须使用仓库技能 `.agents/skills/clothing-review-video-editor/SKILL.md`。

开始剪辑前读取 `config/creator-editorial-profile.json`、`docs/editorial-workflow.md` 和 `docs/feedback/README.md` 中的最新反馈。创作者本次明确意见优先于旧成片推断；旧案例只作证据，不能覆盖最新规范。

分类后的现行规则入口是 `docs/editorial-playbook.md`。换机或接手续剪时同时读取 `docs/local-capability-transfer.md`，核对未随 Git 携带的素材、模型、任务记录与本机依赖。旧 work 脚本不是最新规则的实现证明。

新电脑的文件夹方案见 `docs/new-computer-folder-layout.md`；用户可转发的接手指令见 `docs/wechat-handoff-message.md`。新任务优先在仓库外建立资料目录，使用命令参数指向素材和输出路径。

原始视频、历史成片、抽帧、转写、预览和最终 MP4 保持本地，不提交 Git。Git 只保存代码、机器可读规则、脱敏文字复盘、测试和必要的 EDL 示例。不得使用历史成片的画面作为新预览的渲染输入。

不能把抽帧、编码成功或结构检查称为画面验收。普通正面镜头的眼神、表情、走光、动作边界和切口连贯性需要连续播放复核；创作者未确认前，状态只能是待复看。
