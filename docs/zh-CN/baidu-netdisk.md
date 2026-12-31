# 百度网盘备份适配器

**Languages:** [简体中文](baidu-netdisk.md) · [English](../en/baidu-netdisk.md)

适配器使用百度网盘开放平台的分片上传流程，先预创建远端文件，再上传缺失分片并合并。

## 授权

通过百度开放平台完成应用授权，将返回的 Token 保存到操作系统凭据管理器，再注入进程环境。

```powershell
$env:BAIDU_NETDISK_ACCESS_TOKEN = "<授权流程返回的令牌>"
```

令牌不能放在命令参数、项目文件、日志或聊天记录中。

## 先预览后写入

默认只生成本地计划：

```powershell
python scripts/gov.py backup baidu-upload --source . --target /apps/project-governance --json
```

审查计划后才能显式确认外部写入：

```powershell
python scripts/gov.py backup baidu-upload --source . --target /apps/project-governance --ondup fail --confirm-external-write --json
```

恢复也先预览，只有传入 `--confirm-local-write` 才写本地目标。

```powershell
python scripts/gov.py backup baidu-download --source /apps/project-governance/README.md --target .\README.restored.md --json
python scripts/gov.py backup baidu-download --source /apps/project-governance/README.md --target .\README.restored.md --confirm-local-write --overwrite-local --json
```

目录扫描会跳过 `.git`、`node_modules`、虚拟环境、`build`、`dist` 和常见私钥文件。显式选择的单个文件仍会处理，因为这表示用户有意选择。

## 边界

- 本地预览不需要 Token。
- 外部上传需要 Token 和显式确认。
- 网络失败使用有界重试。
- 不删除远端文件，也不把上传成功当作完整灾备。
- 自动化测试不使用真实账号上传。
