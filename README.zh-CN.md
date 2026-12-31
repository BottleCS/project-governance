**Languages:** [English](README.md) · [简体中文](README.zh-CN.md)

# project-governance

一个面向个人开发者的项目治理工具。

它把项目规则、配置校验、测试入口、安全扫描、依赖检查、备份恢复和跨项目检查放到一个 `gov` 命令下。核心代码保持 Python 标准库，扩展能力通过可选依赖接入，适合长期维护多个项目的个人开发者。

[![CI](https://github.com/BottleCS/project-governance/actions/workflows/governance-ci.yml/badge.svg)](https://github.com/BottleCS/project-governance/actions/workflows/governance-ci.yml)
[![Release](https://img.shields.io/github/v/release/BottleCS/project-governance)](https://github.com/BottleCS/project-governance/releases)
[![License](https://img.shields.io/github/license/BottleCS/project-governance)](LICENSE)

## 它解决什么问题

长期开发多个项目时，问题通常不是不会写代码，而是项目之间的管理方式逐渐失控。

- 规则复制后产生差异
- 测试命令分散，提交前检查不一致
- 依赖和锁文件没有统一检查
- Token、密码或私钥误入仓库
- 备份存在，但从未验证能否恢复
- 新会话无法快速恢复项目上下文
- 一个项目的修复经验无法安全推广到其他项目
- Windows 终端和 JSON 管道出现中文乱码

`project-governance` 将这些问题变成可重复执行的检查和工作流。它默认先检查再修改，涉及上传、发布、删除、恢复和敏感信息时保留明确的确认边界。

## 适合谁

它主要服务于一个人开发多个项目的场景。

- 不要求负责人字段
- 不要求截止时间字段
- 不强制多人审批流程
- 可以管理私有项目和公开项目
- 可以把个人偏好、错误台账和会话总结留在本机

## 核心能力

### 统一命令入口

`scripts/gov.py` 是主要入口。旧的 PowerShell 包装脚本继续保留兼容性。

### 项目配置和规则

- 创建和检查 `.agents/project.yaml`
- 校验 Schema 和依赖配置
- 生成规则模板和项目上下文
- 检测规则冲突和项目状态
- 递归扫描多个项目

### 测试和质量

- 静态检查、单元测试、集成测试、构建测试和恢复测试
- `pytest`、`unittest`、Hypothesis 和 Playwright 的可选接入
- pre-commit 检查文本编码、合并冲突和大文件
- 统一的本地测试入口和 GitHub Actions 入口
- 刁钻场景矩阵，区分真实工作流与隔离构造场景

### 安全和敏感信息

- 只展示敏感信息的名称、来源和状态
- 不把 Token、密码、Cookie 或私钥写入项目仓库
- 支持 Windows Credential Manager 或可选 keyring
- 支持子进程注入和输出脱敏
- 支持加密导出、预览导入和过期预览拒绝
- 支持 gitleaks 扫描和缓存失效检查

### 备份和恢复

- restic 备份、快照列表、恢复和恢复演练
- 恢复演练会校验文件内容，不只检查命令退出码
- 迁移前创建本地快照，失败时自动回滚
- 百度网盘适配器默认只做本地计划，上传必须显式确认

### 错误和经验闭环

- 失败记录在本机私有错误台账
- 错误按家族、根因和适用范围归类
- 记录可执行修复步骤、验证证据和回滚路径
- 失败实践会降低置信度，跨场景验证后才提升规则等级
- 项目仓库只保留脱敏后的方法和项目上下文

## 快速开始

需要 Python 3.10 或更高版本和 Git。

```powershell
git clone https://github.com/BottleCS/project-governance.git
cd project-governance
python -m pip install -r requirements-test.txt
python scripts/gov.py config validate . --json
python scripts/gov.py test
```

核心命令使用 Python 标准库。`requirements-test.txt` 用于测试、加密导出、pre-commit 和可选扩展。

## 常用命令

```powershell
# 项目初始化和校验
python scripts/gov.py project init C:\path\to\project
python scripts/gov.py project check C:\path\to\project --json
python scripts/gov.py config validate C:\path\to\project --json

# 项目状态和多项目检查
python scripts/gov.py inspect health C:\path\to\project --json
python scripts/gov.py inspect source C:\path\to\project --json
python scripts/gov.py inspect portfolio C:\path\to\projects --recursive --json

# 安全检查
python scripts/gov.py security secrets C:\path\to\project --json
python scripts/gov.py security gitleaks C:\path\to\project --json
python scripts/gov.py security workflows C:\path\to\project --json

# 测试和恢复
python scripts/gov.py test --profile focus
python scripts/adversarial_scenarios.py
python scripts/gov.py backup restic-drill --json

# 规则冲突
python scripts/gov.py inspect request-conflicts `
  --request "把当前版本发布到 GitHub" `
  --rule-file C:\path\to\AGENTS.md --json
```

默认的人类输出会隐藏普通成功信息，只保留失败、风险、未验证项和需要决策的内容。使用 `--json` 可以查看完整机器可读结果。

## 项目清单

每个项目可以有一个 `.agents/project.yaml` 文件。

```yaml
schema_version: "1"
project_id: example-project
display_name: 示例项目
visibility: private
repository: https://github.com/example/example-project
language: python
package_manager: uv
test_command: uv run pytest
build_command: uv build
governance_version: "1.1.1"
sensitivity: internal
```

`project_id` 是稳定的机器编号。`display_name` 是给人看的名称，可以修改。单人开发项目不记录负责人和截止时间。

## 敏感信息管理

项目仓库只保存脱敏索引，例如 `secrets.index.yaml`。

```yaml
- name: GITHUB_TOKEN
  source: Windows Credential Manager
  description: GitHub CLI access token
  status: managed
  last_rotated: unknown
```

真实凭据应保存到操作系统凭据管理器、密码管理器、GitHub Secrets 或加密备份仓库。不要把真实 `.env`、Token、密码、私钥、Cookie 或浏览器会话写入 Git。

## 备份建议

建议保留三类副本。

1. 本地 Git 工作副本
2. GitHub 私有或公开远程仓库
3. 加密的 restic 异地仓库

同步目录可以作为 restic 仓库的存储位置，但同步完成不等于恢复可用。发布前和重要迁移后都应执行恢复演练。

## 仓库结构

```text
scripts/       统一命令和治理脚本
project_governance/  配置模型和策略内核
schemas/       Manifest Schema
templates/     项目、规则、交接和复盘模板
tests/         单元、集成、恢复和边界测试
docs/          术语、工作流、恢复和成熟项目经验
.github/       CI、依赖审查和发布工作流
```

## 实验仓库和正式仓库

实验仓库用于快速迭代和长时间验证。

- 实验仓库 `BottleCS/project-governance-lab`
- 正式仓库 `BottleCS/project-governance`

正式仓库只接收经过测试、恢复演练和发布前检查的候选版本。实验仓库历史不会复制到正式仓库，正式仓库从自己的正式版本序列开始。

## 已知边界

- restic 需要单独安装并配置仓库
- 百度网盘真实上传需要用户配置授权 Token，并且每次外部写入都需要确认
- 真实生产数据恢复需要用户自己的恢复演练
- 工具不会自动替用户公开仓库、上传源码或发送凭据
- 个人错误台账、偏好和会话总结只保存在本机私有目录

## 参与贡献

请先阅读 [CONTRIBUTING.md](CONTRIBUTING.md)。安全问题请阅读 [SECURITY.md](SECURITY.md)。

## 许可证

[MIT License](LICENSE)
