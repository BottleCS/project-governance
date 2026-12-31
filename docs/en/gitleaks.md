# Install and use gitleaks locally

**Languages:** [English](gitleaks.md) · [简体中文](../zh-CN/gitleaks.md)






## Installation principles

- Download the platform archive and checksums file from the official gitleaks GitHub Release.
- Verify SHA256 before extracting into a private tool directory. The validated Windows x64 version is 8.30.1 at `%USERPROFILE%\.codex\tools\gitleaks\8.30.1`.
- Do not commit the binary, archive, report, or real secrets.

## Governance entry point

```powershell
python scripts/gov.py security gitleaks . --json
python scripts/gov.py security gitleaks . --no-cache --json
```

The command prefers `gitleaks` on `PATH`, then searches the private tool directory. The default cache stores only redacted aggregate statistics and content fingerprints at `~/.codex/governance/cache/gitleaks.json`. Use `--no-cache` before a commit or whenever the cache is suspect.

## Acceptance checks

- The first scan returns `cache: miss`.
- An unchanged project returns `cache: hit` on a repeat scan.
- A changed commit, staged file, or untracked file returns `cache: miss`.
- `status` is `passed` and `findings` is 0.
