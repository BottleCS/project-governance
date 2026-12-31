# 错误、方案、实践和复盘闭环

**Languages:** [简体中文](learning-loop.md) · [English](../en/learning-loop.md)






`scripts/learning_loop.py` 把错误台账、方案、真实实践、置信度和复盘连接在一条可审计链路上。

```text
错误发现
  ↓
原始问题和目的
  ↓
候选方案
  ↓
真实场景实践
  ↓
预期与实际比较
  ↓
置信度升降
  ↓
复盘和下一步
```

## 统一命令

```powershell
python scripts/gov.py learn start `
  --id encoding-boundary `
  --purpose "保留文档可读性" `
  --original-problem "Windows 输出可能出现乱码" `
  --solution "固定 UTF-8 读写边界" `
  --step "以 UTF-8 字节读取" `
  --step "运行编码检查" `
  --scope "Windows CLI"

python scripts/gov.py learn practice `
  --id encoding-boundary `
  --outcome verified `
  --expected "文档可读" `
  --actual "文档可读" `
  --evidence "真实文档回读和字节检查通过"

python scripts/gov.py learn review --id encoding-boundary
```

## 状态规则

- 成功实践提高置信度
- 失败实践保留预期、实际、证据和修复步骤
- 失败后标记 `needs-review`，不自动扩大适用范围
- 同一证据不重复改变置信度
- 一次实践成功不足以升级为全局规则
- 原始台账只追加，解决状态通过新事件记录

私有事件位于 `~/.codex/governance/learning-loop.jsonl`。项目仓库只保留脱敏后的经验和工作流。
