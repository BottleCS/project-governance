# 命令边界和统一入口

## 统一入口

```powershell
python scripts/gov.py project init <path>
python scripts/gov.py project check <path>
python scripts/gov.py project update <path>
python scripts/gov.py project rollback <path> --backup <snapshot>
python scripts/gov.py config validate <path>
python scripts/gov.py inspect health <path>
python scripts/gov.py inspect portfolio <root> --recursive --json
python scripts/gov.py inspect source <path>
python scripts/gov.py security secrets <path> --json
python scripts/gov.py backup verify <path>
python scripts/gov.py test
```

旧的 `governance.py` 和 PowerShell 入口继续可用，用于兼容已有项目。

## 模块边界

- `project` 管理规则同步生命周期
- `config` 管理 Manifest 和 Schema
- `inspect` 负责状态检查和报告
- `security` 管理敏感信息索引和供应链检查
- `backup` 管理快照、镜像校验和恢复
- `test` 统一调用项目测试

## 百度网盘

百度网盘放在第 6 阶段，作为 `backup` 的外部适配器。核心模块不直接依赖百度账号、Token 或网盘 API。
