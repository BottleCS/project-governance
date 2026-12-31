# 命令边界与统一入口

**Languages:** [简体中文](command-boundaries.md) · [English](../en/command-boundaries.md)






## 统一入口

```powershell
python scripts/gov.py project init <path>
python scripts/gov.py project check <path>
python scripts/gov.py project update <path>
python scripts/gov.py project rollback <path> --backup <snapshot>
python scripts/gov.py config validate <path> --json
python scripts/gov.py config policy policies/default.yaml --json
python scripts/gov.py config dependencies . --json
python scripts/check_encoding.py --json
python scripts/global_rules_check.py --json
python scripts/stage_report.py --phase verify --status checkpoint --summary "验证完成，进入备份" --completed compile --running tests --next backup --json
python scripts/error_ledger.py consolidate --json
python scripts/error_ledger.py extract --json
python scripts/gov.py review error-replay --dry-run --json
python scripts/gov.py review real-workflow --json
python scripts/confidence.py list --json
python scripts/output_policy.py summary --kind backup
python scripts/gov.py inspect health <path> --json
python scripts/gov.py inspect portfolio <root> --recursive --json
python scripts/gov.py inspect request-conflicts --request <text> --rule-file <path> --json
python scripts/gov.py security secrets <path> --json
python scripts/secret_tool.py status <service> <username> --json
python scripts/secret_tool.py run <service> <username> --env <ENV_NAME> -- <command>
python scripts/gov.py security workflows <path> --json
python scripts/gov.py security gitleaks <path> --json
python scripts/gov.py review performance <path> --json
python scripts/gov.py review errors <path> --json
python scripts/gov.py backup restic-drill --json
python scripts/gov.py backup baidu-upload --source <path> --target /apps/project-governance --json
python scripts/gov.py backup baidu-download --source /apps/project-governance/file --target <local-path> --json
python scripts/gov.py test
```

## 模块职责

- `project` 只负责规则同步、版本状态和本地回滚
- `config` 只负责 Manifest 和策略解析
- `inspect` 只读检查源码、健康证据和项目组合
- `inspect request-conflicts` 只读比较请求和规则，不自动选择冲突方
- `security` 只读敏感信息元数据，gitleaks 只返回脱敏统计，不读取或输出真实密钥
- `global_rules_check.py` 只读验证全局规则文件，不修改规则
- `stage_report.py` 只输出阶段摘要，只有显式传入 `--log` 才写入本机文件
- `error_ledger.py consolidate` 和 `extract` 只写本机私有索引，不改项目规则
- `error_ledger.py practice` 只根据显式真实场景结果调整置信度，不自动升级全局规则
- `confidence.py` 只写本机私有置信度记录，不把未经实践验证的计划升级为规则
- `output_policy.py` 只决定摘要层级，不输出或保存不必要的技术编号
- `secret_tool.py` 只通过操作系统凭据后端处理真实值，`status` 不返回值，`run` 只注入子进程并脱敏输出
- `backup` 负责备份适配器、快照验证和恢复演练入口
- `backup baidu-upload` 默认只生成本地计划。只有显式 `--confirm-external-write` 才允许向百度网盘写入
- `backup baidu-download` 默认只生成本地恢复计划。只有显式 `--confirm-local-write` 才写入本地目标
- `review` 负责本机私有会话、错误、规则、性能和冗余复盘
- `test` 调用仓库唯一的治理测试入口

阶段汇报优先显示本阶段结论、已完成、问题、风险、未验证项和下步。正在执行与后续动作合并到下步。目标信息保留在私有结构化记录中，不单独占用人类汇报栏位。普通成功命令合并到阶段结论，失败、冲突和未验证项单独列出。

## 写入边界

写入操作只作用于用户明确指定的项目。更新前要先建立本地恢复基线，检测到规则冲突时生成候选文件，不覆盖用户版本。外部上传、发布、密钥和权限操作不由默认命令自动完成。

错误台账只写本机私有目录。项目仓库可以保留脱敏的复盘方法和项目上下文，不能写入个人偏好、原始会话或真实敏感值。

## 兼容策略

旧 PowerShell 包装器保留兼容已有项目，但不增加新业务逻辑。新能力统一加入 `scripts/gov.py`，旧入口只负责转发。

## 退出码

- `0` 表示检查通过或写入完成
- `2` 表示发现风险、冲突、无效清单或待人工处理项
- `127` 表示可选外部工具未安装
- 其他非零值保留底层工具的失败原因
