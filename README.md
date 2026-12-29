# 项目治理工具包 2.0.0

本机 Codex（含使用同一全局文件的 Orca 账号）先读用户级 `~/.codex/AGENTS.md`。项目规则按需补充。没有项目模块时，全局入口会使用 `~/.codex/governance/.agents/rules/` 的副本。模板与个人偏好分开，脚本不修改用户级入口或同步私人记录。

## 常用指令
- 聊天中发 `gm` 讨论当前议题，或发 `gm：评估离线部署方案` 使用 grill-me 逐题澄清。仅在含此全局约定的代理中触发。没有注册 Orca 快捷键或 PowerShell 别名。
- “按最后的方案实施”适用于已明确的当前范围。只看方案或暂缓的内容不执行。
- 选型按成熟开源优先，逐项对照需求、直接可用部分、改动位置、工作量和回退，参考 [选型规则](.agents/rules/reuse.md)。

## 运行

Windows PowerShell 5.1 或 PowerShell 7，PATH 中需要 Python 3.10+ 的 python.exe。Git 检查另需 Git。脚本只依赖标准库。先在本工具包目录执行只读检查，替换下列路径。

```powershell
$project = 'C:\path\to\project'
$sync = '.\scripts\adopt-project-rules.ps1'
& $sync -Mode Check -Path $project -Json
.\scripts\check-project-health.ps1 -Path $project
.\scripts\check-source-safety.ps1 -Path $project
.\scripts\check-rule-conflicts.ps1 -Path $project
```

- `Check` 检查共享文件差异及入口引用，退出码 0 表示匹配，2 表示需审阅，1 表示执行出错。检查支持 `-Path @($project, $other)`，写入每次仅限一个目录。`-Json` 返回紧凑 JSON，可用 ConvertFrom-Json 解析。
- `Init` 只补缺，已有规则即使冲突也保留。项目入口需填写真实命令和保留项，不能把占位符当成授权。
- `Update` 用 .agents/governance.json 的上次同步哈希或已知 1.1 文件哈希，区分上游更新、本地改动、双边变化和未知来源。只有未改的受管模块自动升级。自定义入口永不被替换。缺引用或入口过旧时，参考 AGENTS.md.new 手动合并需要的段落。
- 本地有改动时输出 .new 候选，已有候选保持原样。`candidate-preserved` 表示候选可能过期，需和本工具包比对。把项目差异移入入口明确引用的 *-local.md，按需手工合并。`Update -Force` 在先备份后覆盖所有不同的受管模块，只有明确核准后使用。不会清理旧候选文件。
- 退出码 2 时 Init 或 Update 可能已写入安全的部分。复核结果、处理候选、重新检查后再提交。跨系统换行变化可能引起差异提示。只对可信项目和模板执行写入。
- 项目接入包含 12 项规则、索引、7 个流程、4 份空白模板及项目入口。`-ModulesOnly` 跳过入口。更新本机按需副本时以 `"$HOME\.codex\governance"` 为目标并使用该选项。检查与更新均由人或已授权流程显式触发。

```powershell
& $sync -Mode Init -Path $project
$result = & $sync -Mode Update -Path $project -Json | ConvertFrom-Json
$result.results
$result.backup
```

## 备份与回退

每次实际写入前在用户主目录 .codex/governance-backups 下生成独立批次，保存被修改的旧内容和操作前后哈希。保留输出中的 backup 路径。没有改动时不产生备份。以下回退仅适用于 V2 脚本的对应快照。

```powershell
.\scripts\verify-backup.ps1 -Path $result.backup
# 需要撤销本批次时才执行下一条
& $sync -Mode Rollback -Path $project -Backup $result.backup
```

回滚拒绝跨项目、损坏备份和写入后再修改的目标。只撤销本批次的文件，可能保留空目录。撤销也会保存反向快照。同机快照不满足异地灾备要求。

普通备份目录核对使用 `.\scripts\verify-backup.ps1 -Source $sourceFolder -Path $backupFolder`，对两个独立目录逐文件核验 SHA-256，拒绝链接，忽略备份多出的文件。选取静止的源目录，避免把不断变化的缓存纳入核对。摘要相符不能替代恢复演练。

## 检查边界与自测
- 健康检查汇总本地 Git、清单和默认记录路径。源码检查只提示基线、工作区、远程名称和敏感路径，不扫描密钥正文或联网。规则检查仅识别结构和部分已知冲突，业务语义需人工复核。
- 运行 `python.exe -I -B .\tests\test_governance.py` 做隔离测试。脚本不安装软件、不提交、不推送、不创建定时任务。
- 项目级记录可从 `.agents/templates/` 取用。用户偏好、账号、旧快照路径、调研原文等私人材料不得进入共享项目。

## 本版选型记录
|需求|原样复用|适配及取舍|验证与撤销|
|---|---|---|---|
|跨项目指令|[AGENTS.md](https://agents.md/) 的 Markdown 入口|加用户级回退和明确触发规则，保留已有项目专属约束|核对生效路径、入口哈希和模块引用，恢复原入口可撤销|
|本地源码检查|[Git](https://git-scm.com/docs/git-status) 的 porcelain 输出|只解析状态、分支、远程名和已入索引路径，不改 Git 配置|在无提交仓库和临时目录验证，只读|
|保留本地模板差异|评估 [Copier 更新流程](https://copier.readthedocs.io/en/stable/updating/)|现有 V1.1 无 Copier 应答文件及模板版本标签，暂不迁入该框架。复用旧 PowerShell 接口，用标准库实现文件基线、候选和回滚|隔离测试历史版本迁移和冲突，按批次撤回|
