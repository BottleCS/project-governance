# Request and rule conflict handling

**Languages:** [English](conflict-resolution.md) · [简体中文](../zh-CN/conflict-resolution.md)






Conflict checks find possible conflicts between a new user request and existing rules, approved scope, or a safety boundary. They organize evidence before a question and never choose a side for the user.

## Command

```powershell
python scripts/gov.py inspect request-conflicts `
  --request "Push the current release to GitHub" `
  --rule-file C:\path\to\AGENTS.md --json
```

Exit codes:

- `0` means no decision-required conflict was found.
- `3` means a conflict was found and the user must decide.
- `2` means the input or rule file is invalid.

## Decision

After a conflict, explain both sides, the rule source, affected scope, risk, recommendation, and one rework example. The user can choose:

```powershell
python scripts/gov.py inspect request-conflicts `
  --request "Push the current release to GitHub" `
  --rule-file C:\path\to\AGENTS.md `
  --decision scope-limited --record-conflict --json
```

`keep-rule` keeps the original rule, `accept-request` accepts the current request, `scope-limited` applies it only to this task or project, and `defer` postpones the conflicting step.

## Recording boundary

Conflict records live in `~/.codex/governance/conflicts.jsonl` and contain only the request hash, rule file, conflict identifier, and decision. Raw requests, credentials, and personal sensitive information are not stored.

Safety boundaries, credential protection, and unauthorized external operations cannot be bypassed by an ordinary request. Use conflict checks together with the project's `inspect conflicts` command. The former checks a request against rules. The latter checks whether project rule files have drifted.
