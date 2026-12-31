# project-governance
**Languages:** [English](README.md) · [简体中文](README.zh-CN.md)


A local-first project governance toolkit for developers who maintain multiple repositories alone.

`project-governance` brings project rules, manifest validation, test entry points, security scans, dependency checks, backup and restore drills, conflict detection, and cross-project review behind one `gov` command. The core runs on the Python standard library. Optional integrations add capabilities without making the governance layer itself a new dependency risk.

[![CI](https://github.com/BottleCS/project-governance/actions/workflows/governance-ci.yml/badge.svg)](https://github.com/BottleCS/project-governance/actions/workflows/governance-ci.yml)
[![Release](https://img.shields.io/github/v/release/BottleCS/project-governance)](https://github.com/BottleCS/project-governance/releases)
[![License](https://img.shields.io/github/license/BottleCS/project-governance)](LICENSE)

## What it solves

When one person maintains several projects, the recurring risk is usually coordination drift rather than writing code.

- Copied rules diverge over time.
- Test commands and pre-commit checks become inconsistent.
- Dependencies and lock files are not checked in one place.
- Tokens, passwords, or private keys enter a repository by accident.
- A backup exists but has never been restored.
- A new session cannot quickly recover project context.
- A fix learned in one project cannot be safely reused elsewhere.
- Windows terminals and JSON pipes corrupt non-ASCII text.

This toolkit turns those risks into repeatable checks and workflows. It checks before changing files and keeps explicit confirmation boundaries for uploads, releases, deletion, restores, and sensitive information.

## Who it is for

The default workflow is designed for a single developer managing multiple public or private projects.

- No owner field is required.
- No due-date field is required.
- Multi-person approval is not imposed.
- Personal preferences, error records, and session summaries stay on the local machine.
- Project repositories receive only sanitized project context and reusable workflows.

## Core capabilities

### One command entry point

`scripts/gov.py` is the main entry point. Legacy PowerShell wrappers remain available for compatibility.

### Project configuration and rules

- Create and validate `.agents/project.yaml`.
- Validate schemas and dependency configuration.
- Generate rule templates and project context.
- Detect rule conflicts and project health risks.
- Scan a workspace recursively.

### Testing and quality

- Static, unit, integration, build, and restore tests.
- Optional pytest, unittest, Hypothesis, and Playwright integration.
- pre-commit checks for encoding, merge conflicts, and large files.
- One local test entry point reused by GitHub Actions.
- Adversarial scenario matrices that distinguish real workflows from isolated constructed tests.

### Security and secrets

- Show secret names, sources, and status without exposing values.
- Keep tokens, passwords, cookies, and private keys out of repositories.
- Use Windows Credential Manager or optional `keyring` backends.
- Inject values into child processes and redact command output.
- Support encrypted export, import preview, and expired-preview rejection.
- Run gitleaks scans with cache invalidation checks.

### Backup and restore

- restic backup, snapshot listing, restore, and recovery drills.
- Recovery drills verify restored file contents, not only command exit codes.
- Workspace migration creates a local snapshot and rolls back on failure.
- The Baidu Netdisk adapter creates a local plan by default. External upload still requires explicit confirmation.

### Error and learning loop

- Failures are recorded in a private local ledger.
- Similar errors are grouped by family, root cause, and scope.
- Records keep actionable repair steps, evidence, and rollback paths.
- Failed practices lower confidence. Cross-scenario evidence is required before a rule is promoted.
- Repositories keep only sanitized methods and project context.

## Quick start

Requirements are Python 3.10 or newer and Git.

```powershell
git clone https://github.com/BottleCS/project-governance.git
cd project-governance
python -m pip install -r requirements-test.txt
python scripts/gov.py config validate . --json
python scripts/gov.py test --profile standard
```

The core commands use the Python standard library. Install `requirements-test.txt` for tests, encrypted export, pre-commit, and optional integrations.

## Common commands

```powershell
# Initialize and validate a project
python scripts/gov.py project init <path>
python scripts/gov.py config validate <path> --json

# Inspect one project or a workspace
python scripts/gov.py inspect health <path> --json
python scripts/gov.py inspect portfolio <workspace> --recursive --json

# Security checks
python scripts/gov.py security gitleaks <path> --no-cache --json
python scripts/gov.py security workflows <path> --json

# Tests and recovery
python scripts/gov.py test --profile release
python scripts/gov.py backup restic-drill --json

# Rule conflict review
python scripts/gov.py inspect request-conflicts --request "Publish the current release to GitHub" --json
```

Human-readable output is intentionally quiet for ordinary success. It focuses on failures, risks, unverified items, and decisions. Use `--json` for complete machine-readable output.

## Project manifest

Each project can contain `.agents/project.yaml`.

```yaml
schema_version: "1"
project_id: example-project
display_name: Example project
visibility: private
repository: https://github.com/example/example-project
language: python
package_manager: uv
test_command: uv run pytest
build_command: uv build
governance_version: "1.1.1"
sensitivity: internal
```

`project_id` is the stable machine identifier. `display_name` is the human-facing name and may change. Single-developer projects do not record owners or due dates.

## Secrets management

Repositories store metadata such as `secrets.index.yaml`, never real values.

```powershell
python scripts/secret_tool.py list
python scripts/secret_tool.py status --service github
python scripts/secret_tool.py set --service github --username release-token
python scripts/secret_tool.py run --env GITHUB_TOKEN -- gh auth status
```

Real credentials belong in an operating-system credential manager, a password manager, GitHub Secrets, or an encrypted backup repository. Never commit `.env` files, tokens, passwords, private keys, cookies, or browser sessions.

## Backup guidance

Keep three independent copies when the project matters:

1. A local Git working copy.
2. An authorized GitHub remote, public or private as appropriate.
3. An encrypted restic repository stored separately.

A synchronized directory can hold a restic repository, but synchronization is not proof that recovery works. Run a restore drill before a release and after important migrations.

## Repository layout

```text
scripts/              Unified commands and governance scripts
project_governance/   Configuration models and policy core
policies/             Default policy definitions
schemas/              Project manifest schemas
templates/            Project, rule, handover, and review templates
tests/                Unit, integration, recovery, and boundary tests
docs/en/              English documentation
docs/zh-CN/           Simplified Chinese documentation
.github/              CI, dependency review, and release workflows
```

## Documentation

- [English documentation index](docs/README.md)
- [简体中文](docs/README.zh-CN.md)
- [English contribution guide](CONTRIBUTING.en.md)
- [English security policy](SECURITY.en.md)

## Lab and formal repositories

The lab repository is for rapid iteration and long-running validation. The formal repository accepts candidates only after tests, restore drills, and release checks.

- Lab: `BottleCS/project-governance-lab`
- Formal: `BottleCS/project-governance`

The formal repository has its own release history. Lab history is not copied into it.

## Known boundaries

- restic must be installed and configured separately.
- Real Baidu Netdisk upload needs a user-provided authorization token, and every external write requires confirmation.
- Production-data recovery still needs a drill against the user's own repository.
- The toolkit never publishes a repository, uploads source code, or sends credentials on the user's behalf without authorization.
- Personal error ledgers, preferences, and session summaries remain in the local private directory.

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md) and the [English contribution guide](CONTRIBUTING.en.md). Report security issues according to [SECURITY.md](SECURITY.md) / [English](SECURITY.en.md).

## License

MIT. See [LICENSE](LICENSE).
