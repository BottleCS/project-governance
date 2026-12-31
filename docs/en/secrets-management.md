# Secrets management

**Languages:** [English](secrets-management.md) · [简体中文](../zh-CN/secrets-management.md)






## Basic principle

Repositories store secret metadata, never real values. Metadata includes the name, source, purpose, status, and rotation hint. Real tokens, passwords, private keys, and certificates belong in a credential manager.

## Recommended locations

| Information | Recommended location | Is the value stored in the repository? |
| --- | --- | --- |
| Local GitHub login | Git Credential Manager or `gh auth` | Only the source description |
| CI token | GitHub Actions Secrets | No |
| Local service password | Windows Credential Manager or a password manager | No |
| SSH private key | User key directory with correct permissions | Never commit it |
| Test sample | Redacted `.env.example` or a template | Placeholders only |

## Checks

```powershell
python scripts/gov.py security secrets . --json
gitleaks detect --no-banner
```

`security secrets` parses only metadata in `.agents/secrets.index.yaml`. A malformed index returns failure instead of silently becoming an empty index. CI also runs gitleaks. Record scanner versions and false-positive handling. One zero-result scan is not proof of absolute safety.

The Baidu adapter reads only `BAIDU_NETDISK_ACCESS_TOKEN` from the process environment. Inject it from an operating-system credential manager or an approved secret manager. Never put it in command history, a manifest, logs, or a repository.

Use `python scripts/secret_tool.py` as the common entry point. `set` performs hidden input and stores it in the operating-system credential store. `status` returns metadata. `run --env <NAME> -- <command>` injects the value only into a child process. The tool never falls back to a plaintext file and never writes the value to an audit record. See [`docs/en/secrets-tool.md`](secrets-tool.md).

## Leak response

1. Revoke or rotate the real credential immediately.
2. Save a private local event record without writing the value to project logs.
3. Check Git history, workflow logs, and build artifacts.
4. If public history must be rewritten, create a complete backup and confirm a force push separately.
5. Add the root cause and executable prevention steps to the error review, scoped to the current project first.
