# gitleaks 本地安装与使用

**Languages:** [简体中文](gitleaks.md) · [English](../en/gitleaks.md)






## 安装原则

- 从 gitleaks 官方 GitHub Release 下载对应平台压缩包和 checksums 文件。
- 下载后先校验 SHA256，再解压到本机私有工具目录。当前 Windows x64 验证版本为 8.30.1，目录为 `%USERPROFILE%\\.codex\\tools\\gitleaks\\8.30.1`。
- 不把二进制、压缩包、报告或真实密钥写入项目仓库。

## 治理入口

```powershell
python scripts/gov.py security gitleaks . --json
python scripts/gov.py security gitleaks . --no-cache --json
```

命令优先使用 PATH 中的 `gitleaks`，其次发现本机私有工具目录。默认缓存只保存脱敏统计和内容指纹，缓存位于 `~/.codex/governance/cache/gitleaks.json`。提交前或怀疑缓存时使用 `--no-cache`。

## 验收

- 首次扫描返回 `cache: miss`
- 未改变项目重复扫描返回 `cache: hit`
- 提交、暂存或未跟踪文件变化后返回 `cache: miss`
- `status` 为 `passed` 且 `findings` 为 0
