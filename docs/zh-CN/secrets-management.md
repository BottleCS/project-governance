# 敏感信息管理

**Languages:** [简体中文](secrets-management.md) · [English](../en/secrets-management.md)






## 基本原则

仓库只保存敏感信息的元数据，不保存真实值。元数据包含名称、来源、用途、状态和轮换提示，真实 Token、密码、私钥和证书由凭据管理器保存。

## 推荐位置

| 信息 | 推荐位置 | 仓库是否保存 |
| --- | --- | --- |
| 本机 GitHub 登录态 | Git Credential Manager 或 `gh auth` | 只保存来源说明 |
| CI Token | GitHub Actions Secrets | 不保存值 |
| 本机服务密码 | Windows Credential Manager 或密码管理器 | 不保存值 |
| SSH 私钥 | 用户密钥目录并设置正确权限 | 不提交 |
| 测试样例 | 脱敏的 `.env.example` 或模板 | 只能是占位符 |

## 检查方式

```powershell
python scripts/gov.py security secrets . --json
gitleaks detect --no-banner
```

`security secrets` 只解析 `.agents/secrets.index.yaml` 的元数据。索引格式错误会返回失败，不允许静默当作空索引。CI 还会运行 gitleaks。扫描结果应记录工具版本和误报处理，不要因为一次零结果就认定绝对安全。

百度网盘适配器只从 `BAIDU_NETDISK_ACCESS_TOKEN` 进程环境读取令牌。令牌应由操作系统凭据管理器或批准的密钥管理器注入，不能写入命令历史、Manifest、日志或项目仓库。

通用入口是 `python scripts/secret_tool.py`。使用 `set` 隐藏录入并存入操作系统凭据库，使用 `status` 查看元数据，使用 `run --env <NAME> -- <command>` 将值只注入子进程。工具不会回退到明文文件，也不会把值写入审计记录。完整用法见 [`docs/secrets-tool.md`](secrets-tool.md)。

## 泄露处理

1. 立即吊销或轮换真实凭据。
2. 保存本机私有事件记录，不把值写入项目日志。
3. 检查 Git 历史、工作流日志和构建产物。
4. 如果需要改写公开历史，先建立完整备份并单独确认强制推送。
5. 将根因和可执行预防步骤写入错误复盘，适用范围先限定在当前项目。
