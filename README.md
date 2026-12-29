# project-governance

个人项目治理工具，帮助你把多个项目的规则、测试、安全检查、备份恢复和项目上下文统一起来。

它适合一个人长期维护多个项目的场景。工具把成熟的 Git、GitHub Actions、Dependabot、gitleaks 和 restic 组合起来，再提供统一命令和项目清单，减少重复配置，降低源码丢失、规则漂移、依赖失控和接续困难的风险。

[![CI](https://github.com/BottleCS/project-governance/actions/workflows/governance-ci.yml/badge.svg)](https://github.com/BottleCS/project-governance/actions/workflows/governance-ci.yml)
[![Release](https://img.shields.io/github/v/release/BottleCS/project-governance)](https://github.com/BottleCS/project-governance/releases)
[![License](https://img.shields.io/github/license/BottleCS/project-governance)](LICENSE)

## 这个项目解决什么问题

长期开发多个项目时，常见问题包括：

- 项目规则复制后逐渐不一致
- 测试命令分散，提交前后检查不一致
- 锁文件和依赖版本没有统一管理
- Token、密码或私钥误提交
- 本地代码没有远程副本
- 有备份却没有验证过恢复
- 新会话无法快速恢复项目上下文
- 一个项目修复的问题无法安全推广到其他项目

`project-governance` 将这些检查整理成可复用的项目级入口。它保存项目元数据和规则索引，执行只读检查，生成机器可读报告，并为有风险的写入操作保留备份和回滚边界。

## 核心优势

### 统一而轻量

使用一个 `gov` 入口管理项目规则、配置、检查、安全和备份。已有的 Python 和 PowerShell 入口继续兼容。

### 适合个人开发

项目清单只记录项目身份、技术栈、测试、备份和安全属性，不要求负责人、截止时间或多人审批模型。

### 先发现问题再修改

`validate`、`health`、`source` 和 `portfolio` 默认以检查为主。规则更新会识别本地修改，生成候选文件，并保留回滚快照。

### 测试和 CI 使用同一入口

本地可以运行和 CI 相同的治理测试。项目可以声明自己的测试命令，治理工具负责统一调度和报告。

### 敏感信息默认不暴露

`secrets` 只查看敏感信息索引，不保存或输出 Token、密码、私钥和 Cookie 的真实值。

### 备份以恢复为目标

工具提供 restic 备份、快照列表、恢复和恢复演练入口。备份结果需要通过校验和真实恢复确认。

## 快速开始

需要 Python 3.10 或更高版本和 Git。

```powershell
git clone https://github.com/BottleCS/project-governance.git
cd project-governance
python -m pip install -r requirements-test.txt
python scripts/gov.py config validate . --json
python scripts/gov.py test
```

## 常用命令

```powershell
# 项目规则
python scripts/gov.py project init C:\path\to\project
python scripts/gov.py project check C:\path\to\project
python scripts/gov.py project update C:\path\to\project

# 配置和项目检查
python scripts/gov.py config validate C:\path\to\project --json
python scripts/gov.py inspect health C:\path\to\project --json
python scripts/gov.py inspect source C:\path\to\project --json
python scripts/gov.py inspect portfolio C:\path\to\projects --recursive --json

# 敏感信息索引
python scripts/gov.py security secrets C:\path\to\project --json

# 测试
python scripts/gov.py test

# restic 备份和恢复
python scripts/gov.py backup create --source C:\path\to\project --repository <restic-repository>
python scripts/gov.py backup list --repository <restic-repository>
python scripts/gov.py backup restore --snapshot <id> --target C:\restore-test --repository <restic-repository>
python scripts/gov.py backup drill --snapshot <id> --target C:\restore-drill --repository <restic-repository>
```

## 项目清单

每个项目可以使用 `.agents/project.yaml`：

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
governance_version: "1.0.0"
sensitivity: internal
```

`project_id` 是稳定的机器编号，`display_name` 是给人看的项目名称。项目清单不包含负责人和截止时间。

## 敏感信息管理

仓库只保存 `.agents/secrets.index.yaml` 这样的索引文件：

```yaml
- name: GITHUB_TOKEN
  source: gh auth or Windows Credential Manager
  description: GitHub CLI access token
  status: managed
  last_rotated: unknown
```

真实凭据应保存到操作系统凭据管理器、密码管理器、GitHub Secrets 或加密备份仓库。不要把真实 `.env`、Token、密码、私钥、Cookie 或浏览器会话写入 Git。

## 规则和测试模型

```text
project   规则生命周期
config    Manifest 和 Schema
inspect   项目状态和组合报告
security  敏感信息和供应链检查
backup    备份、恢复和演练
test      统一测试入口
```

治理测试按静态、单元、冒烟、集成、构建、安全和恢复逐层扩展。项目可以只启用适合自身的层级，但发布前必须满足项目声明的必需检查。

## GitHub 集成

仓库内包含：

- GitHub Actions
- Dependabot
- Dependency Review
- gitleaks
- 固定提交 SHA 的第三方 Actions
- Release 工作流

GitHub 规则集可以进一步要求 Pull Request、CI 状态检查和禁止强制推送。

## 备份边界

建议同时保留：

1. 本地 Git 工作副本
2. GitHub 私有或公开远程仓库
3. 加密的 restic 异地仓库

网盘同步目录可以作为 restic 仓库的存储位置，但同步完成不能替代恢复演练。百度网盘适配器暂不包含在 `1.0.0` 中。

## 设计原则

- Git 记录源码和规则变化
- Manifest 记录项目事实
- Schema 约束配置格式
- CI 运行统一检查
- 凭据保存在专门的安全存储中
- 备份必须可以恢复
- 失败检查返回明确退出码
- 写入前保护可恢复基线
- 个人经验先在会话和项目中验证，再考虑推广到全局规则

## 正式版本和实验版本

正式仓库发布稳定版本，当前版本为 `1.0.0`。实验开发在私有实验仓库中进行，实验版本与正式版本可以不同。

## 已知限制

- 百度网盘适配器尚未实现
- restic 需要单独安装
- 项目清单校验目前覆盖核心字段和常用类型
- 真实恢复演练需要用户配置备份仓库后执行
- 工具不会自动替用户公开仓库或上传敏感数据

## 参与贡献

请先阅读 [CONTRIBUTING.md](CONTRIBUTING.md)。安全问题请阅读 [SECURITY.md](SECURITY.md)。

## 许可证

[MIT License](LICENSE)
