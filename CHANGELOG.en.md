# Changelog

**Languages:** [English](CHANGELOG.en.md) · [简体中文](CHANGELOG.md)

## 1.1.3 - 2026-12-31

- Fetch complete Git history in CI so the gitleaks Action can resolve the push range and scan it instead of failing on a missing parent revision.

## 1.1.2 - 2026-12-31

- Add an English canonical README with a Simplified Chinese switcher and a complete `docs/en` / `docs/zh-CN` documentation layout.
- Add bilingual documentation parity and local-link checks to pre-commit and GitHub Actions.
- Repair the Windows encoding guide and add English companion guides for contribution, security, changelog, and glossary documents.

## 1.1.1 - 2026-12-31

- Fix the backup-redaction test so clean CI runners do not need a local restic binary for unit tests.
- Keep the real restic recovery drill in a separate CI step.

## 1.1.0 - 2026-12-31

- Add the gitleaks adapter, private learning loop, actionable error ledger, Baidu Netdisk adapter, secret tool, conflict detector, test profiles, UTF-8 gate, stage reports, confidence tracking, change gate, and output policy.
- Keep the core standard-library based and pin GitHub Actions to immutable revisions.

## 4.0.0 - 2026-12-29

- Add the unified `gov` command, manifest validation, recursive portfolio scans, metadata-only secret index, restic boundaries, Dependabot, Dependency Review, and gitleaks CI checks.

## 3.0.0 - 2026-12-29

- Add manifest schema validation, strict mode, dependency checks, static/unit/build/recovery verification, pre-commit, GitHub Actions, and restore-drill documentation.

## 1.0.0 - 2026-12-29

- Publish the first tested formal project-governance release candidate.
