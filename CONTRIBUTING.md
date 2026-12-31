# Contributing

**Languages:** [简体中文](CONTRIBUTING.md) · [English](CONTRIBUTING.en.md)


1. 创建独立分支
2. 修改规则、代码或文档
3. 运行 `python scripts/gov.py test`
4. 运行 `python scripts/gov.py config validate . --json`
5. 检查暂存差异，确认没有凭据和个人信息
6. 提交 Pull Request

规则和模板变更需要同时更新文档与测试。新命令必须明确模块边界、退出码和回滚行为。
