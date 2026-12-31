# Mature Open-Source Patterns and Adoption

**Languages:** [English](mature-patterns.md) · [简体中文](../zh-CN/mature-patterns.md)






This project reuses proven boundaries and evidence models from mature open-source projects. The core remains runnable with the Python standard library. External tools stay optional so governance does not become a new dependency risk.

## Extracted patterns

| Source | Core idea | Applied here | Deferred |
| --- | --- | --- | --- |
| [OpenSSF Scorecard](https://github.com/ossf/scorecard) | Collect repeatable probe evidence and turn it into risk-oriented remediation | `inspect health` exposes `maturity.checks` with `pass`, `fail` and `unknown` | Do not copy remote scoring or present local checks as a complete security audit |
| [pre-commit](https://pre-commit.com/) | Run fast deterministic checks on staged changes, then use CI for the full suite | `.pre-commit-config.yaml` runs dependency, workflow-pin and compile checks. Tests run at pre-push and in CI | Keep heavyweight scans out of the single-developer commit path |
| [Renovate](https://docs.renovatebot.com/) and Dependabot | Group dependency updates and merge only after tests pass | Keep Dependabot grouping and require CI for lockfile changes | Do not enable automatic merge yet |
| [restic](https://restic.readthedocs.io/) | Snapshots, verification, retention and restore drills form one loop | `backup restic-drill` performs a temporary real backup, `check`, restore and content hash comparison | A production remote restore still needs a separate drill |
| [SLSA](https://slsa.dev/spec/v1.0/) and [Sigstore](https://docs.sigstore.dev/cosign/signing/overview/) | Build origin must be traceable, and release signing should use short-lived identity | Candidate releases record source commit, test result and artifact inventory | Do not publish automatically or store long-lived signing keys locally |
| [uv](https://docs.astral.sh/uv/concepts/resolution/) and [pip-tools](https://pip-tools.pypa.io/) | Separate direct dependencies from resolved lock results | Keep the core dependency-free and test dependencies pinned and auditable | Add generated lock validation before migrating every project |
| [Trivy](https://trivy.dev/docs/dev/target/filesystem/) and gitleaks | Scan files, lockfiles and configuration, while explaining scanner assumptions | Continue gitleaks in CI. Projects with dependencies may opt into Trivy | A clean scan is not treated as proof of absolute security |
| [GitHub reusable workflows](https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows) | Centralize stable CI and pass explicit inputs and secrets | Keep lab workflows independently readable before extracting shared workflows | Do not bind lab and formal repositories too early |

## Implemented in this round

1. Migration accepts only a real Git repository root, skips dirty projects, and writes private logs.
2. A failed migration restores an existing `project-context.md` and keeps the snapshot for review.
3. Workspace cataloging detects duplicate `project_id` values. Lab, candidate and formal copies now use unique IDs.
4. The core works without PyYAML through a standard-library compatibility parser. PyYAML remains an optional enhancement.
5. `inspect health` reports evidence-based maturity checks. Unknown evidence is counted separately and is never reported as a pass.
6. CI pins Action references to commit hashes and runs tests, a smoke check, secret scanning and manifest validation through one entry point.

## Next optimization order

### High priority

- Add a repeatable local restore drill with snapshot, target, verification summary and rollback result.
- Separate direct test dependencies from a generated lock file and validate generated output in CI.
- Keep local maturity history and compare trends instead of relying on a single score.

### Medium priority

- Add workflow static checks and Action reference drift detection.
- Generate source commit, test summary, manifest hash and optional Sigstore materials for formal candidates.
- Gradually converge PowerShell wrappers on `gov.py`, retaining a documented compatibility period.

### Deferred

- Production remote restore drills for Baidu Netdisk and other external cloud providers.
- DVC or other large-artifact versioning until a project actually needs it.
- Automatic merge and automatic publishing until restore drills and release evidence are stable.

## Decision rules

- Prefer configuration and thin adapters over copying upstream implementations.
- Verify locally first. External permissions, uploads, releases and key operations still require separate confirmation.
- Every new rule must state its scope, evidence source, failure handling and rollback path.
