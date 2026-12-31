# 成熟开源项目思路与采用情况

**Languages:** [简体中文](mature-patterns.md) · [English](../en/mature-patterns.md)

本项目优先复用成熟开源项目的边界、证据和回滚思路，核心仍保持 Python 标准库可运行。

## 重要来源

- [OpenSSF Scorecard](https://github.com/ossf/scorecard)：用可重复探针证据支撐风险修复。
- [pre-commit](https://pre-commit.com/)：暂存修改先快速检查，完整套件放在 CI。
- [Dependabot](https://github.com/dependabot) 和 [Renovate](https://docs.renovatebot.com/)：分组更新依赖，必须通过测试。
- [restic](https://restic.readthedocs.io/)：把快照、校验和恢复演练放在一条闭环。
- [SLSA](https://slsa.dev/spec/v1.0/) 和 [Sigstore](https://docs.sigstore.dev/cosign/signing/overview/)：保留候选发布的来源证据。
- [uv](https://docs.astral.sh/uv/concepts/resolution/) 和 [pip-tools](https://pip-tools.pypa.io/)：分离直接依赖和锁定结果。
- [Trivy](https://trivy.dev/docs/dev/target/filesystem/) 和 [gitleaks](https://github.com/gitleaks/gitleaks)：扫描文件、配置和锁文件。

## 本项目的采用


1. 只迁移干净的高置信 Git 项目，失败时保留快照。
2. 用标准库兼容解析器减少强制依赖。
3. 把通过、失败和未知证据分开统计。
4. CI 固定 Action 提交哈希，统一运行测试、扫描和 Manifest 校验。

## 优先顺序

- 高：本地恢复演练、锁文件校验、成熟度趋势历史。
- 中：工作流静态检查、候选发布证据、PowerShell 包装器收敛。
- 暂缓：生产云恢复、DVC 和自动发布。

## 决策原则

- 优先配置和薄适配层，不重新实现上游系统。
- 先在本地验证，外部权限、上传、发布和密钥操作仍需单独确认。
- 每条新规则写明适用范围、证据来源、失败处理和回滚路径。
