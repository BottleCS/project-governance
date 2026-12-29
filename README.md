# project-governance

个人项目治理工具，帮助统一项目规则、配置校验、测试、敏感信息索引、备份恢复和项目组合检查。

## 快速开始

```powershell
python scripts/gov.py config validate . --json
python scripts/gov.py inspect health . --json
python scripts/gov.py inspect portfolio C:\path\to\projects --recursive --json
python scripts/gov.py security secrets . --json
python scripts/gov.py test
```

## 命令分组

- `project` 管理规则初始化、检查、更新和回滚
- `config` 校验项目 Manifest
- `inspect` 检查源码状态、健康状态和项目组合
- `security` 查看敏感信息索引并运行安全检查
- `backup` 调用 restic 进行备份、列表、恢复和演练
- `test` 运行治理工具测试

旧版 `scripts/governance.py` 和 PowerShell 入口继续兼容。

## 项目清单

项目使用 `.agents/project.yaml`。`project_id` 是稳定机器编号，`display_name` 是可修改的人类名称。个人开发项目不记录负责人和截止时间。

## 敏感信息

`secrets` 只显示名称、来源、用途和状态，不显示真实 Token、密码或私钥。真实值应保存到操作系统凭据管理器、密码管理器或 GitHub Secrets。

## 备份

建议使用 Git、私有远程和加密 restic 仓库。网盘适配器暂未实现。网盘同步目录不能替代恢复演练。

## 开发

```powershell
python -m pip install -r requirements-test.txt
python scripts/gov.py test
```

详见 `docs/4.0-guide.md`、`docs/command-boundaries.md` 和 `docs/secrets-management.md`。
