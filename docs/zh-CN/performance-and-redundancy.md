# 性能与冗余

**Languages:** [简体中文](performance-and-redundancy.md) · [English](../en/performance-and-redundancy.md)






## 性能检查

```powershell
python scripts/gov.py review performance . --json
```

性能记录保存在本机私有目录。比较同一环境下的趋势，不把一次运行当作结论。组合扫描使用受控并行，单个项目失败时保留其他项目结果。

## 冗余检查

```powershell
python scripts/gov.py review redundancy . --json
```

冗余检查识别重复命令、重复规则和同一功能的多个入口。兼容入口可以暂时存在，但只能转发到统一内核，不能分叉出不同的业务逻辑。

## 性能原则

- 先测量再优化，保留基线和时间戳
- 扫描时优先读取清单和索引，避免无目的地读取全部源码
- 复用有效结果，但清单、规则、锁文件或依赖版本变化时必须失效
- 并行任务设置上限，避免在单人工作站上争抢磁盘和 Git 锁

## 当前去重结构

- `scripts/tool_locator.py` 统一解析 restic 和 gitleaks 的显式路径、PATH 和私有安装目录。各工具仍保留原有 `resolve_binary` 函数作为边界。
- `scripts/invoke-gov.ps1` 统一处理 PowerShell 兼容入口的 Python 启动和退出码传递。包装器只做参数翻译，不再复制运行逻辑。
- `scripts/redundancy.py` 会同时输出兼容包装器和共享实现，后续新增入口时优先扩展共享实现。
