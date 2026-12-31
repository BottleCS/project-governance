# Command boundaries and the unified entry point

**Languages:** [English](command-boundaries.md) · [简体中文](../zh-CN/command-boundaries.md)






## Unified entry point

```powershell
python scripts/gov.py project init <path>
python scripts/gov.py project check <path>
python scripts/gov.py project update <path>
python scripts/gov.py project rollback <path> --backup <snapshot>
python scripts/gov.py config validate <path> --json
python scripts/gov.py config policy policies/default.yaml --json
python scripts/gov.py config dependencies . --json
python scripts/check_encoding.py --json
python scripts/global_rules_check.py --json
python scripts/stage_report.py --phase verify --status checkpoint --summary "Verification complete; moving to backup" --completed compile --running tests --next backup --json
python scripts/error_ledger.py consolidate --json
python scripts/error_ledger.py extract --json
python scripts/gov.py review error-replay --dry-run --json
python scripts/gov.py review real-workflow --json
python scripts/confidence.py list --json
python scripts/output_policy.py summary --kind backup
python scripts/gov.py inspect health <path> --json
python scripts/gov.py inspect portfolio <root> --recursive --json
python scripts/gov.py inspect request-conflicts --request <text> --rule-file <path> --json
python scripts/gov.py security secrets <path> --json
python scripts/secret_tool.py status <service> <username> --json
python scripts/secret_tool.py run <service> <username> --env <ENV_NAME> -- <command>
python scripts/gov.py security workflows <path> --json
python scripts/gov.py security gitleaks <path> --json
python scripts/gov.py review performance <path> --json
python scripts/gov.py review errors <path> --json
python scripts/gov.py backup restic-drill --json
python scripts/gov.py backup baidu-upload --source <path> --target /apps/project-governance --json
python scripts/gov.py backup baidu-download --source /apps/project-governance/file --target <local-path> --json
python scripts/gov.py test
```

## Module responsibilities

- `project` handles rule synchronization, version state, and local rollback.
- `config` parses manifests and policies.
- `inspect` performs read-only source, health-evidence, and portfolio checks.
- `inspect request-conflicts` compares a request with rules and never chooses a side automatically.
- `security` reads secret metadata only. gitleaks returns redacted statistics and never prints real secrets.
- `global_rules_check.py` validates global rule files without modifying them.
- `stage_report.py` prints a stage summary and writes a local file only when `--log` is explicit.
- `error_ledger.py consolidate` and `extract` write private indexes and do not change project rules.
- `error_ledger.py practice` changes confidence only from an explicit real-scenario result and never promotes a global rule automatically.
- `confidence.py` writes private confidence records and does not promote an unverified plan.
- `output_policy.py` selects summary detail without emitting unnecessary technical identifiers.
- `secret_tool.py` uses an operating-system credential backend. `status` never returns values. `run` injects only into a child process and redacts captured output.
- `backup` provides backup adapters, snapshot checks, and restore drills.
- `backup baidu-upload` creates a local plan by default. Only `--confirm-external-write` allows a Baidu Netdisk write.
- `backup baidu-download` creates a local restore plan by default. Only `--confirm-local-write` writes the local target.
- `review` handles private session, error, rule, performance, and redundancy reviews.
- `test` calls the repository's single governance test entry point.

Stage reports prioritize the current conclusion, completed work, problems, risks, unverified items, and the next step. Running work is merged into the next step. Ordinary successes are summarized. Failures, conflicts, and unverified items are called out separately.

## Write boundary

Writes affect only projects explicitly named by the user. Create a local recovery baseline before updating. When a rule conflict is detected, create a candidate file instead of overwriting the user's version. External uploads, releases, key operations, and permission changes are never automatic.

The error ledger is private. A project repository may contain sanitized review methods and project context, but never personal preferences, raw conversations, or real secret values.

## Compatibility strategy

Legacy PowerShell wrappers remain for existing projects but add no new business logic. New capabilities belong in `scripts/gov.py`; old entry points only forward to it.

## Exit codes

- `0` means a check passed or a write completed.
- `2` means a risk, conflict, invalid manifest, or manual item was found.
- `127` means an optional external tool is not installed.
- Other non-zero codes preserve the underlying tool's failure reason.
