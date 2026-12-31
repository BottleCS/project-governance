# 需求与规则冲突处理

**Languages:** [简体中文](conflict-resolution.md) · [English](../en/conflict-resolution.md)






规则冲突检查用于发现“用户新需求”和“已有规则、已批准范围或安全边界”之间的可能冲突。它是询问前的证据整理工具，不会替用户选择一方。

## 命令

```powershell
python scripts/gov.py inspect request-conflicts `
  --request "推送 GitHub 并发布当前版本" `
  --rule-file C:\path\to\AGENTS.md --json
```

退出码含义如下。

- `0` 表示未发现需要决策的冲突
- `3` 表示发现冲突，需要用户决定
- `2` 表示输入或规则文件错误

## 决策

发现冲突后，先向用户说明冲突双方、规则来源、影响范围、风险、推荐项和一个返工反例。用户可以选择以下决策。

```powershell
python scripts/gov.py inspect request-conflicts `
  --request "推送 GitHub 并发布当前版本" `
  --rule-file C:\path\to\AGENTS.md `
  --decision scope-limited --record-conflict --json
```

`keep-rule` 保留原规则，`accept-request` 接受当前需求，`scope-limited` 只在本次任务或指定项目适用，`defer` 暂缓冲突步骤。

## 记录边界

冲突记录位于 `~/.codex/governance/conflicts.jsonl`，只保存需求哈希、规则文件、冲突编号和决策。原始需求、凭据和个人敏感信息不会写入记录。

安全边界、凭据保护和未授权外部操作不能被普通需求绕过。冲突检测应与具体项目的 `inspect conflicts` 一起使用。前者检查请求与规则，后者检查项目规则文件是否漂移。
