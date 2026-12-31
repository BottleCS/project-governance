# 通用敏感信息工具

**Languages:** [简体中文](secrets-tool.md) · [English](../en/secrets-tool.md)






`scripts/secret_tool.py` 是与具体服务无关的本机凭据入口。它把敏感信息处理拆成四个边界。

- `set` 使用隐藏输入写入操作系统凭据存储
- `status` 只返回是否存在和后端名称，不返回真实值
- `list` 列出所有已登记凭据的名称、介绍、来源和状态，不读取并不显示真实值
- `run` 将凭据只注入子进程环境，捕获输出并脱敏
- `redact` 对标准输入做脱敏后输出
- `export` 用口令加密导出凭据包，可选将加密文本写入剪贴板
- `import` 先预览加密包，显式确认后才写入本地凭据存储
- `copy` 显式确认后把单个凭据写入剪贴板，倒计时结束或剪贴板变化时自动清除
- `delete` 需要显式 `--confirm`

OAuth 登录、应用创建和用户授权仍由服务自己的流程完成。授权完成后，把得到的 Token 交给本工具保存，不要把 Token 放进命令参数、项目文件或聊天记录。

## 后端

Windows 默认使用 Windows Credential Manager。它通过 `CredWrite` 和 `CredRead` 访问当前用户的系统凭据库。其他平台使用可选的 Python `keyring` 后端。没有可用的操作系统凭据后端时工具会失败，不会回退到明文文件。

Windows 凭据库的编程接口由 Microsoft 文档说明，[CredWrite](https://learn.microsoft.com/en-us/windows/desktop/api/WinCred/nf-wincred-credwritea)、[CredRead](https://learn.microsoft.com/windows/win32/api/wincred/nf-wincred-credreadw)。跨平台扩展参考成熟的 [Python keyring](https://github.com/jaraco/keyring)。

## 百度网盘示例

先通过百度开放平台完成账号授权，拿到 `access_token`。不要在聊天中发送它。

```powershell
python scripts/secret_tool.py set baidu-netdisk access_token
```

命令会两次隐藏输入 Token，成功后只显示服务名和后端名称。

查看已登记的凭据名称和介绍。

```powershell
python scripts/secret_tool.py list --json
```

导出使用口令加密包。加密包可复制到其他设备，导出和导入都不会在终端显示真实值。

```powershell
python scripts/secret_tool.py export `
  --item baidu-netdisk/access_token `
  --output .\secrets.bundle `
  --confirm-export
python scripts/secret_tool.py import .\secrets.bundle
python scripts/secret_tool.py import .\secrets.bundle --confirm-local-write
```

导出时可将加密包文本写入剪贴板。剪贴板只包含加密内容，不包含凭据明文。

```powershell
python scripts/secret_tool.py export `
  --output .\secrets.bundle `
  --confirm-export --clipboard --clipboard-seconds 60
```

如果确实需要临时粘贴单个凭据，必须显式确认。工具会在倒计时结束时清除，也会在剪贴板被其他程序替换时清除。Windows 没有提供可靠的全局粘贴事件，因此不伪装成能精确判断“粘贴完成”。

```powershell
python scripts/secret_tool.py copy baidu-netdisk access_token `
  --confirm-clipboard --seconds 30
```

检查状态时不会显示值。

```powershell
python scripts/secret_tool.py status baidu-netdisk access_token --json
```

通过工具运行百度上传，Token 只存在于子进程环境中。

```powershell
python scripts/secret_tool.py run baidu-netdisk access_token `
  --env BAIDU_NETDISK_ACCESS_TOKEN -- `
  python scripts/gov.py backup baidu-upload `
    --source . --target /apps/project-governance `
    --confirm-external-write --json
```

下载恢复也使用同一入口。

```powershell
python scripts/secret_tool.py run baidu-netdisk access_token `
  --env BAIDU_NETDISK_ACCESS_TOKEN -- `
  python scripts/gov.py backup baidu-download `
    --source /apps/project-governance/README.md `
    --target .\README.restored.md `
    --confirm-local-write --overwrite-local --json
```

删除凭据需要明确确认。

```powershell
python scripts/secret_tool.py delete baidu-netdisk access_token --confirm
```

## 记录和边界

- 审计文件只记录时间、动作、服务、用户名、后端和状态，位于 `~/.codex/governance/secret-events.jsonl`
- 审计文件不记录 Token、授权码、SecretKey、命令完整参数或子进程环境
- `run` 捕获 stdout 和 stderr 后再输出，发现完整 Token 会替换为 `<redacted>`
- 工具不会自动申请 OAuth 权限，不会接受协议，不会上传文件，也不会删除远端文件
- 外部上传、发布和权限变更仍需要调用方的显式确认参数
- 凭据轮换时重复执行 `set`，旧值会被同一服务和用户名覆盖
