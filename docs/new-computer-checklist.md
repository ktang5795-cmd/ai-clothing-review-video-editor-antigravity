# 新电脑环境与接手检查

本页只管理环境与接手操作，剪辑判断统一见[现行手册R00–R12](editorial-playbook.md)。Git携带规则与程序，不保证另一模型或缺资料的环境作出相同视觉判断。

## 必读与本地资料

从仓库根目录启动Codex，读AGENTS和仓库技能，先选[新一期流程](one-pass-task-workflow.md)或[复盘流程](feedback-learning-workflow.md)，确认本期事实后读手册、profile摘要和[最新反馈索引](feedback/README.md)，归组后检索适用案例。按[能力迁移](local-capability-transfer.md)核对续剪所需原片、参考、EDL、审片记录和本地模型；新任务不必复制全部旧任务。目录见[文件夹方案](new-computer-folder-layout.md)，保持代码与媒体分开。未推送的规则不会随远端克隆取得，接手时核对所用提交及工作区状态。

## 环境自查

1. 安装/配置Python 3.11+、FFmpeg和FFprobe；需要的本地分析依赖按requirements配置。二进制环境和模型不随Git，不能盲目拷贝旧venv。
2. 复制`config/runtime.example.json`为被Git忽略的`config/runtime.local.json`，填写本机实际工具路径，不能照抄旧盘符。
3. 执行本期自查：

```powershell
python -m backend.doctor --config config/runtime.local.json --sources "D:\服装测评视频资料\待剪任务\本期\01_原素材" --task-output "D:\服装测评视频资料\待剪任务\本期\03_剪辑结果"
```

Windows也可用`scripts/check-new-computer.ps1 -Sources "原素材目录" -TaskOutput "结果目录"`。不在PATH时补`-Python`、`-Ffmpeg`、`-Ffprobe`实际路径；自查脚本只检查，不自动下载或上传。

`doctor.ready`检查基础工具、必要文件及本期样本读/临时写能力，不证明全部原片可解码、动作理解或连续视觉审片。可选视觉/转写库缺少不等于基础剪辑失败。权限/路径/依赖故障先定位解决，不能把单次错误当流程终点。

## 开始新一期

私下复制本期原片到独立任务目录并保持只读；复制`config/task-intake.example.json`为本地副本，填本期目录及要求，不提交绝对路径。按[连续执行流程](one-pass-task-workflow.md)推进到首款充分长可检验样片，再逐款/整期；不要在这里维护另一份容量、首尾和动作规则。

从`config/delivery-requirements.example.json`复制本期交付要求到任务目录，记录必需穿法及当期范围。检查命令与EDL字段见[技术示例](preview-workflow.md)；审片及诊断许可范围遵守手册R10，手机配音见[传输与母版](phone-transfer-and-master.md)。

迁移验证使用下一期陌生素材的首次结果，保留首版/修订和真实证据状态；旧例复现或程序测试通过不能代替创作者对新片的评价。

新任务/续跑优先使用[本地任务入口](local-task-runner.md) `python scripts/edit-task.py`，默认高清；旧基础渲染器仍默认预览参数。复制完整任务目录后更新本机原片/输出路径，执行`check`，不能只复制视频就声称续跑记录齐备。
