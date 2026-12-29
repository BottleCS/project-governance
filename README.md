# project-governance 1.0.0

首个正式公开版本。用于个人项目规则同步、配置校验、测试、敏感信息索引、备份恢复入口和项目组合检查。

实验仓库中的开发过程保留在 `project-governance-lab`。本仓库只发布经过测试的稳定版本。

## 快速开始

```powershell
python -m pip install -r requirements-test.txt
python scripts/gov.py config validate . --json
python scripts/gov.py test
```

更多命令和安全边界请阅读 `docs/4.0-guide.md` 和 `docs/command-boundaries.md`。

百度网盘适配器不包含在 1.0.0 中。
