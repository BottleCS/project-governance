# Changelog

**Languages:** [简体中文](CHANGELOG.md) · [English](CHANGELOG.en.md)




## 1.1.3 - 2026-12-31

- CI 检出完整 Git 历史，使 gitleaks 可以解析 push 范围，避免因父提交缺失而中断。

## 1.1.2 - 2026-12-31

- 新增英文主 README、简体中文切换链接和 `docs/en` / `docs/zh-CN` 双语文档目录。
- 在 pre-commit 和 GitHub Actions 中增加双语文档配对、相对链接和 UTF-8 检查。
- 修复 Windows 编码指南，并补充贡献、安全、更新日志和术语表的英文配套文档。

## 1.1.1 - 2026-12-31

- 修复备份脱敏测试依赖本机 restic 的问题，确保干净 CI 环境可以先运行单元测试。
- 保留真实 restic 恢复演练在独立 CI 步骤执行。

## 1.1.0 - 2026-12-31

- Add a local gitleaks adapter with checksum-verified installation guidance, redacted aggregate output and content-fingerprint caching.
- Add `gov security gitleaks` with cache invalidation for Git HEAD, tracked changes, staged changes and untracked file content.
- Add a private experience loop for reproducible workflows, cross-scenario reuse checks, session summaries and periodic reviews.
- Add a private actionable error ledger with resolved-state verification and sanitized project-level guidance.
- Make `project init` create missing directories and user-owned `project.yaml` and `secrets.index.yaml` templates.
- Reject placeholder project metadata during validation while preserving user-owned Manifest values during updates.
- Remove owner and deadline fields from single-developer project templates.
- Add real onboarding, recovery, cache and performance scenario tests.
- Make machine-readable CLI JSON ASCII-safe at Windows shell boundaries.
- Discover restic from PATH or `~/.codex/tools/restic/<version>` and include an install hint when unavailable.
- Add a standard-library Baidu Netdisk adapter with local planning, explicit external-write confirmation, token redaction, retry and three-step upload.
- Add single-file Baidu Netdisk restore through list, metadata, dlink and atomic local replacement with explicit local-write confirmation.
- Add a standalone OS-backed secret tool for hidden input, metadata status, child-process injection and output redaction.
- Add request-versus-rule conflict detection with explicit user decisions and private hashed records.
- Add automatic, standard and release test profiles with change-based local selection.
- Add a UTF-8 and mojibake pre-commit gate for repository text files.
- Add executable global-rule effectiveness checks and compact stage reports.
- Add a private grouped error index with learning fields and repeat-scenario consolidation.
- Add priority-ranked rule extraction with purpose, original problem, goal status and confidence updates from real practice.
- Add generic confidence tracking for plans, rules and workflows with explicit purpose and acceptance outcomes.
- Add a change gate and output policy for ideas received during a running workflow.
- Prefer semantic delivery summaries and suppress opaque commit, snapshot and CI identifiers in normal output.
- Reject zero-byte files before network access because the Open Platform precreate flow does not reliably support them.
- Align duplicate handling with the maintained Baidu Netdisk SDK mapping, where `overwrite` uses `rtype=2`.
- Pin GitHub Actions to Node 24 compatible immutable revisions.

## 4.0.0 - 2026-12-29

- Add the unified `gov` command entry point.
- Add project configuration validation.
- Add recursive multi-project scanning and parallel checks.
- Add the metadata-only sensitive information index command.
- Add restic backup, restore and drill command boundaries.
- Add formal YAML parsing.
- Pin GitHub Actions to commit SHAs.
- Add Dependabot, Dependency Review and gitleaks CI checks.
- Remove owner and deadline fields.
- Keep the Baidu Netdisk adapter out of the core release.

## 3.0.0 - 2026-12-29

- Add manifest schema validation, strict mode and dependency checks.
- Add static, unit, build and recovery verification entry points.
- Add OpenSSF Scorecard inspired evidence checks and compatibility documentation.
- Add pre-commit, GitHub Actions and restore-drill documentation.

## 1.0.0 - 2026-12-29

- Publish the first tested formal project-governance release candidate.

- Document a mature Windows UTF-8 boundary strategy for PowerShell and Python CLI output.
