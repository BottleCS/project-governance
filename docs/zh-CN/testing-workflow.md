# 测试工作流

**Languages:** [简体中文](testing-workflow.md) · [English](../en/testing-workflow.md)






本项目的测试顺序固定为先验证功能边界，再验证性能。性能结果不能覆盖功能失败。

每条测试证据必须标注执行性质。`真实问题工作流`表示直接使用当前治理仓库、当前私有台账和当前用户输入来验证实际问题。`构造隔离测试`表示使用临时仓库、合成请求、MemoryStore、固定输入或故障注入。`模拟测试`表示使用 mock 替代真实依赖。`计划/预览`表示没有执行写入。构造隔离测试和模拟通过都不能表述为真实问题已经解决，真实外部账号或生产数据还必须单独标注。

## 一轮测试的顺序

1. 运行受影响的最小测试集，确认输入、输出、错误状态和副作用。
2. 运行规则冲突矩阵，确认高风险请求暂停、低风险请求继续、记录只保留哈希和脱敏信息。
3. 运行经验闭环序列，分别验证成功、失败、未决、重复证据和跨范围复用。重点检查目的和原始问题没有漂移，失败会降低置信度，未决不会被标记为达成。
4. 运行恢复和故障注入，验证中断、损坏输入、重复操作、回滚和内容校验。
5. 运行全量测试、静态检查、依赖锁检查、编码检查和凭据扫描。
6. 功能全部通过后，记录真实场景基线，再进行规模和长时性能观察。

## 测试方法组合

- 参数化矩阵用于覆盖规则类别、授权状态和输入边界。
- Hypothesis 状态机用于生成经验实践序列，检查置信度和状态转换的不变量。
- 故障注入用于模拟损坏密文、过期预览、未提交项目、恢复中断和外部工具缺失。
- 差分测试把治理决策与简单内存模型或旧版本契约比较，避免只断言命令退出码。
- 恢复测试必须校验文件内容，不只校验备份命令成功。
- 长时测试按独立风险轮换场景。每个场景记录预期、实际、证据和是否改变后续判断。
- 变异测试可在大版本前抽样运行，用于确认测试确实能发现关键条件被删除或放宽。它不替代功能、恢复和真实场景测试。

## 当前入口

```powershell
python -m pytest -q tests/test_conflict_check.py tests/test_learning_loop.py tests/test_confidence_stateful.py
python scripts/gov.py test --profile focus
python scripts/gov.py test --profile release
python scripts/recovery_drill.py --json
python scripts/restic_recovery_drill.py --json
python scripts/check_encoding.py --json
python scripts/check_dependencies.py . --json
python scripts/gitleaks_scan.py . --json
pre-commit run --all-files
```

## 采用的成熟思路

- Open Policy Agent 将策略决策与执行分离，并为策略提供参数化测试和覆盖率检查。
- Hypothesis 的 RuleBasedStateMachine 让测试生成有顺序的操作序列，适合验证经验闭环状态转换。
- pytest 的参数化和隔离补丁用于构造边界矩阵和故障注入。补丁范围必须在单个测试结束时恢复。

参考资料

- [Open Policy Agent policy testing](https://www.openpolicyagent.org/docs/policy-testing)
- [Hypothesis stateful testing](https://hypothesis.readthedocs.io/en/latest/stateful.html)
- [pytest parametrization](https://docs.pytest.org/en/stable/how-to/parametrize.html)
- [pytest monkeypatch](https://pytest.org/en/latest/how-to/monkeypatch.html)

## 超大刁钻场景矩阵

`scripts/adversarial_scenarios.py` 是新的多样化入口。它把当前治理仓库、当前规则和当前私有台账标为 `real-problem-workflow`，把临时仓库、故障注入、MemoryStore 和 mock 标为 `constructed-isolated`。构造场景只能证明逻辑边界，不能代替真实账号、生产数据或外部发布证据。

矩阵包含规则冲突排列、成功静默输出、Windows Unicode JSON 边界、百度网盘无写入预览、敏感信息过期预览、迁移回滚、restic 成功恢复清理、gitleaks 未跟踪文件缓存失效、pre-commit 暂存范围和错误账本分支。默认只输出失败和未验证项，完整 JSON 只在显式使用 `--json` 时输出。

```powershell
python scripts/adversarial_scenarios.py
python scripts/adversarial_scenarios.py --json
```

场景设计参考 Git unusual-path 测试、Gitleaks 的工作树扫描、pre-commit 的暂存文件边界、restic 的 check/restore 约束和 Open Policy Agent 的策略测试分离原则。

- [Git test README](https://github.com/git/git/blob/master/t/README)
- [Gitleaks](https://github.com/gitleaks/gitleaks)
- [pre-commit hooks](https://github.com/pre-commit/pre-commit-hooks/blob/main/README.md)
- [restic working with repositories](https://github.com/restic/restic/blob/master/doc/045_working_with_repos.rst)
- [restic restore](https://github.com/restic/restic/blob/master/doc/050_restore.rst)
