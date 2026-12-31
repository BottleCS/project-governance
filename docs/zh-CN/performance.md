# 性能优化原则

**Languages:** [简体中文](performance.md) · [English](../en/performance.md)






## 当前做法

工具先做范围确认，再读取相关清单和规则。递归组合检查只在明确要求时启用，使用受控并行并聚合目录风险。性能数据写入本机私有历史，项目仓库不保存个人会话信息。

## 优化顺序

1. 删除重复入口和重复扫描。
2. 为 Manifest、规则目录和锁文件建立内容哈希。
3. 对未变化项目复用只读检查结果。
4. 对变化项目按影响范围扩大回归测试。
5. 记录耗时、失败原因和恢复结果，形成趋势。

## 不做的优化

不为了追求速度关闭安全检查，不用同机缓存替代备份，不把未知证据自动当作通过，也不在未经确认时上传或发布结果。


## 本轮真实基线

在 Windows 临时项目和当前实验仓库上实测，`config validate` 约 0.6 秒，组合项目扫描约 0.3 秒，完整治理测试约 15 秒。前两项主要耗时来自 Python 进程启动、Git 查询和目录扫描，完整测试主要耗时来自测试数量和隔离启动。当前没有证据表明解析或文件扫描占据主要 CPU 时间。

因此本轮保持 Python 标准库内核，不把整套工具重写为 Go 或 Rust。这样保留了现有命令、JSON 输出、Windows 兼容性和低安装成本。

## Go 与 Rust 的引入门槛

- 当组合扫描在目标规模上超过 1 秒每 100 个项目，或性能历史显示文件遍历占总耗时 30% 以上时，先做 Go 并发扫描器原型。
- 当安全解析、锁文件解析或大文件处理占总耗时 30% 以上，且需要更严格的内存安全边界时，先做 Rust 解析器原型。
- 原型必须保持 `gov.py` 的 CLI 和 JSON 契约，提供 Python 薄适配、等价性测试、失败回退到 Python 实现的路径，并比较冷启动、峰值内存、错误可诊断性和跨平台打包成本。
- 没有达到门槛前，优先减少重复子进程、复用只读检查结果和按影响范围扫描。任何语言替换都要以实测收益和可回退为验收条件。
- Gitleaks local scan baseline: about 2.95 seconds with `--no-cache`, about 1.3 to 1.8 seconds on a repeated cached run after the first cold scan. The cache stores only an aggregate redacted result in the private governance directory.
- The gitleaks cache fingerprint includes Git HEAD, tracked diffs, staged diffs, untracked file content hashes and the binary metadata. `--no-cache` is available for a forced full scan.
