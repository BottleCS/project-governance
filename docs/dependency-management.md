# 依赖管理策略

## 目标

依赖升级必须可复现、可审查、可回滚。每个项目提交 manifest 和锁文件，依赖更新通过 Pull Request 进入，并经过统一 CI。

## 默认方案

- Python 使用 `pyproject.toml` 配合 `uv.lock`、`poetry.lock` 或明确锁定的 requirements 文件
- Node.js 使用 `package.json` 配合 `package-lock.json`、`pnpm-lock.yaml` 或 `yarn.lock`
- 依赖版本更新由 Dependabot 提交 PR
- 依赖 PR 必须通过静态检查、单元测试、冒烟测试、构建测试和安全扫描
- 大版本升级单独评估，并记录回滚方案
- 禁止提交 `node_modules`、虚拟环境、构建产物和未审查的 vendored 依赖

## 升级节奏

- 安全漏洞立即处理
- 运行时依赖每月检查
- 开发依赖每月或每季度检查
- 锁文件与 manifest 必须同一提交更新

## 选择 Renovate 的条件

项目数量超过十个、需要跨仓库统一分组和升级窗口时，再评估 Renovate。当前优先使用 GitHub 原生 Dependabot，减少维护系统数量。
