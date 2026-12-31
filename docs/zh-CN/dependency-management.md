# 依赖管理

**Languages:** [简体中文](dependency-management.md) · [English](../en/dependency-management.md)






## 目标

依赖管理要同时保证可复现、安全更新和低维护成本。核心治理命令不安装第三方包，测试和扫描工具才作为可选扩展。

## 推荐分层

1. 直接依赖写入 `requirements-test.in`，只记录项目明确使用的包。
2. 解析后的固定版本写入 `requirements-test.txt`，提交到 Git 并由 CI 安装。
3. 依赖更新由 Dependabot 或 Renovate 按组提交，不能直接改生产代码。
4. 修改直接依赖或锁文件时运行完整测试、冒烟检查和秘密扫描。
5. 发现误报或不兼容时记录原因和范围，禁止无说明地长期锁旧版本。

## 本仓库

- 核心命令只依赖 Python 标准库。
- `PyYAML` 是可选增强。没有它时使用受限的标准库 YAML 兼容解析器。
- `requirements-test.in` 是直接测试依赖清单。
- `requirements-test.txt` 是 CI 使用的固定版本清单。
- `pre-commit` 固定在测试工具锁中，提交前和 CI 使用同一组本地 hooks。
- 依赖目录、虚拟环境、构建产物和缓存禁止提交。

## 更新流程

```powershell
python scripts/check_dependencies.py --json
python -m unittest discover -s tests -p 'test_*.py' -v
python scripts/gov.py config validate . --json
```

如果使用 pip-tools，更新方式是先修改 `.in` 文件，再执行 `pip-compile` 生成固定版本文件。若使用 uv，提交 `uv.lock` 并在 CI 中验证锁文件没有漂移。项目只选择一种锁定工具，避免两个解析器产生冲突结果。

## 安全边界

- 不提交 Token、密码、私钥、`.env` 或凭据缓存。
- 依赖扫描结果要保留工具和数据库版本，不能把单一扫描器的零结果当作绝对安全。
- 外部依赖必须核对维护状态、许可、平台支持和离线限制。
- 大文件和实验数据需要单独的对象存储或 DVC 方案，不塞进源码仓库。
