# 规则分类、覆盖关系与维护边界

2026-12-02按用户要求统一整理。整理前基线是Git提交`943120c`；旧文本原文可从该提交同路径追溯，没有删除反馈、分析、案例、旧EDL或用户素材。

## 当前入口分工

| 文件 | 唯一职责 |
| --- | --- |
| [AGENTS.md](../AGENTS.md) | 项目约束及必读导航，不逐日追加剪辑规范 |
| [仓库技能](../.agents/skills/clothing-review-video-editor/SKILL.md) | 任务路由及不可丢失的执行约束 |
| [editorial-playbook.md](editorial-playbook.md) | R00–R12分类现行判断的主表 |
| [creator-editorial-profile.json](../config/creator-editorial-profile.json) | 配套结构化摘要，保留开头、容量、结构、画面等字段 |
| [one-pass-task-workflow.md](one-pass-task-workflow.md) | 自查→首款→逐款→整期的顺序、成果及交接点 |
| [feedback-learning-workflow.md](feedback-learning-workflow.md) | 证据、规则应用、更正及首版跨期验证 |
| [editorial-workflow.md](editorial-workflow.md) | 旧链接兼容导航，不维护第二套规范 |
| [cases/index.json](cases/index.json) | 有条件正反例，含来源、时间和证据状态，不是通用自动模型 |
| [feedback/README.md](feedback/README.md)、analysis | 明确意见和历史取证记录，不按日期全量加载成活跃规则 |
| [new-computer-checklist.md](new-computer-checklist.md)、[local-capability-transfer.md](local-capability-transfer.md) | 环境操作和本地资料迁移，不另抄编辑规范 |
| [phone-transfer-and-master.md](phone-transfer-and-master.md)、[preview-workflow.md](preview-workflow.md) | 传输/画质及命令示例，不能覆盖视觉验收规则 |

## 全部规则类别

R00来源优先级；R01素材/存储；R02归组/排序；R03容量；R04开场/总览/品类引入；R05面料/讲解；R06功能/状态；R07筛废；R08衔接/变速；R09精美结尾；R10执行/验收；R11画质/换机；R12学习/维护。每类细则只在主表维护，其他文件按职责引用。

## 已解决的重复和冲突

| 历史表述或歧义 | 现行处理 | 依据位置 |
| --- | --- | --- |
| 所有单品正文全身开头 | 上衣半身，裤/裙/连衣裙/套装全身；一段精华 | R04，11月8日明确确认 |
| 普通/套装固定秒数上下限 | 充分长版，时间仅容量参考，不删独立有效内容、不塞废片 | R03，11月10日确认 |
| 同类集中优先、最后才问顺序 | 归组后一次确认，指定正文顺序优先，总览独立 | R02，11月27日确认 |
| 撩发、低头、触脸一律废片 | 明确功能及结果可留，排除无关整理，未知待判 | R06–R07，11月27日及后续补证 |
| 露腰/短裤都算走光 | 普通皮肤、商品安全内衬和意外内衣暴露分别判 | R06–R07 |
| 动作必须等手完全垂下、结果固定留秒数 | 依据本主题必要信息，领型示意和结构测试区别对待 | R06、R08 |
| 裙装之后不许出现领口 | 可在裙装后完整讲领口；避免已开主题被打断后补结果 | R05、R08及12月2日更正 |
| 自然插兜、抱臂或动手都不是精美 | 有观赏价值的自然摆姿允许，无关整理另判 | R07、R09 |
| 按stage或required范围覆盖就算看懂 | 源事件独立建立，段内变化和两端实际画面都检查 | R06–R10 |
| 单款JSON、整期后拆单款等于逐款完成 | 先有单款视频、容量及真实审片状态，再组装 | R10及12月2日跳步复盘 |
| 抽帧、播放可控、编码或门禁成功等于画面验收 | 分开技术、结构、连续播放及创作者确认状态 | R10 |
| `--height`提高就是无损母版 | 实际编码/源质量/兼容性分开验证，技术重导不升级编辑验收 | R11 |
| 最后一个`latest_feedback`日期块总是优先 | 不再以陈旧日期块作入口；当前分类摘要和有条件案例分别维护 | R00、R12 |

旧反馈正文保留当时语境；其中绝对规则和旧实现状态可能已被上述覆盖。少量高风险旧入口已增加历史提示，不能把历史“现行新增规范”重新激活。

## 配置迁移与程序边界

完整v10配置保留在[历史快照](rules-history/creator-profile-through-v10.json)，状态明确为非活跃。当前profile按类别组织，将`priority_correction_*`、`reference_observations_*`、陈旧`latest_feedback`、旧款确认及待办从活跃层移出；对应长期判断归并到现行分类，具体例子留案例/反馈。

`opening`、`body`、`action_semantics`、`visual_review`及`case_library`保留，原0.6秒、5秒、7.3秒、容量参考、单段引入和严格眼神等数字/关键约束保留。功能例外和自然摆姿仅消除历史绝对表述，不降低基本筛废和审片标准。`default-rules.json`保留基础参数和现行入口，裤子旧候选信息移入独立历史快照，不作为第二套裁决规则。

代码核对：当前`backend.doctor`检查profile存在；`plan_audit`、`editorial_review`等主要按EDL、审片记录及程序内检查工作，没有自动读取profile全部文字规则。整理不新增视觉模型，也不把配置改动当成自动选段已实现。

现有阶段审计仍按`intro→appearance_material→fit_function→side_back→beauty_ending`标签检查，只有裤子`mobility_after_side_back`是明确支持的有限例外。若当期明确创作编排超出现有字段，记录真实冲突并评估实现，不能为通过检查误标画面或宣称程序已支持任意语义排序。本次不改渲染或门禁运行逻辑。

## 迁移时仍不得丢失的历史状态

- 军绿色60.5秒仅旧单款认可；灰套装v9漏第二侧抬腿仍失败。
- 素材4旧3:44俏皮动作的暂保留只属于该旧任务，不能泛化。
- 带妆八款是全范围采样复盘资料完成，未重剪、未全片连续原生逐帧验收；长外套意外内裤报告仍未定位。
- 旧参考缺源片或精确映射的记录保留在原报告，不补造对应。
- 当前下一步仍是下一期陌生素材首版验证，尚未验证；本次整理不重剪旧例、不提升旧交付状态。

## 以后怎样更新

先找R类别，核对明确意见及适用范围；改该章节与配置相应字段，案例写条件/反例/来源。检查活跃入口和旧案例是否需更正，原证据留档。改变机器可检查约束时另核实现状和测试；只整理文字不声称实现进步。统一检查链接、JSON、数字约束及未决状态，推送后核对本地/远端提交。

## 本次整理校验

检查了修改文档的相对引用、13个规则分类及配置锚点、两份历史JSON与整理前版本的完整一致性、关键数字和容量策略、当前陌生素材验证待进行状态。既有`test_plan_audit`、`test_editorial_review`、`test_delivery_check`、`test_doctor_task`共41项测试通过。本次没有修改backend运行逻辑或生成新视频；这些检查不代表视觉剪辑效果获得验证。
