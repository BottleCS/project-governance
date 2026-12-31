# Testing workflow

**Languages:** [English](testing-workflow.md) · [简体中文](../zh-CN/testing-workflow.md)






This project verifies functional boundaries before performance. A performance result cannot override a functional failure.

Every test evidence item must state its execution type. `real-problem-workflow` uses the current governance repository, current private ledger, and current user input to verify a real problem. `constructed-isolated` uses a temporary repository, synthetic request, MemoryStore, fixed input, or fault injection. `simulated` replaces a real dependency with a mock. `plan/preview` performs no write. Constructed or mocked success cannot be described as solving a real problem. Real accounts and production data must be labeled separately.

## Order of one test round

1. Run the smallest affected test set and confirm inputs, outputs, error state, and side effects.
2. Run the rule-conflict matrix and confirm high-risk requests pause, low-risk requests continue, and records retain only hashes and redacted data.
3. Run the learning-loop sequence for success, failure, undecided, duplicate evidence, and cross-scope reuse. Confirm that purpose and original problem do not drift, failures lower confidence, and undecided practice is not marked as achieved.
4. Run recovery and fault injection for interruption, corrupt input, repeated operations, rollback, and content verification.
5. Run the full suite, static checks, dependency-lock checks, encoding checks, and secret scans.
6. After functionality passes, record a real-scenario baseline and then observe scale and long-duration performance.

## Method combination

- Parameterized matrices cover rule categories, authorization state, and input boundaries.
- Hypothesis state machines generate ordered practice sequences and verify confidence and state-transition invariants.
- Fault injection covers corrupt ciphertext, expired previews, dirty projects, interrupted recovery, and missing external tools.
- Differential tests compare governance decisions with a simple memory model or an older contract instead of checking only exit codes.
- Recovery tests verify file content, not only backup command success.
- Long-running tests rotate independent risks. Each scenario records expected, actual, evidence, and whether it changed the next decision.
- Sampled mutation testing before a major release confirms that tests can catch removed or weakened conditions. It does not replace functional, recovery, or real-scenario testing.

## Current entry points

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

## Mature ideas used

- Open Policy Agent separates policy decisions from execution and provides parameterized policy tests and coverage checks.
- Hypothesis `RuleBasedStateMachine` generates ordered operations, which fits confidence-state transitions in the learning loop.
- pytest parameterization and isolated monkeypatching build boundary matrices and fault injection. Patches must be restored at the end of each test.

References

- [Open Policy Agent policy testing](https://www.openpolicyagent.org/docs/policy-testing)
- [Hypothesis stateful testing](https://hypothesis.readthedocs.io/en/latest/stateful.html)
- [pytest parametrization](https://docs.pytest.org/en/stable/how-to/parametrize.html)
- [pytest monkeypatch](https://pytest.org/en/latest/how-to/monkeypatch.html)

## Adversarial scenario matrix

`scripts/adversarial_scenarios.py` is the diverse scenario entry point. It labels the current governance repository, current rules, and current private ledger as `real-problem-workflow`. Temporary repositories, fault injection, MemoryStore, and mocks are `constructed-isolated`. Constructed scenarios prove logic boundaries only. They do not replace real accounts, production data, or external release evidence.

The matrix covers permutations of rule conflicts, silent success output, Windows Unicode JSON boundaries, no-write Baidu Netdisk previews, expired secret previews, migration rollback, successful restic cleanup, gitleaks cache invalidation for untracked files, pre-commit staged boundaries, and error-ledger branches. By default, only failures and unverified items are printed. Complete JSON is available with `--json`.

```powershell
python scripts/adversarial_scenarios.py
python scripts/adversarial_scenarios.py --json
```

Scenario design follows Git unusual-path tests, Gitleaks work-tree scanning, pre-commit staged-file boundaries, restic check/restore constraints, and Open Policy Agent's separation of policy tests from execution.

- [Git test README](https://github.com/git/git/blob/master/t/README)
- [Gitleaks](https://github.com/gitleaks/gitleaks)
- [pre-commit hooks](https://github.com/pre-commit/pre-commit-hooks/blob/main/README.md)
- [restic working with repositories](https://github.com/restic/restic/blob/master/doc/045_working_with_repos.rst)
- [restic restore](https://github.com/restic/restic/blob/master/doc/050_restore.rst)
