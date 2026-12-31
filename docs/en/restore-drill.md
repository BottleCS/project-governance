# Restore drill records and method

**Languages:** [English](restore-drill.md) · [简体中文](../zh-CN/restore-drill.md)






## Local governance restore drill

Use this command to verify that the toolkit creates a snapshot, rolls back generated files, and leaves the temporary project empty after rollback.

```powershell
python scripts/recovery_drill.py --json
```

The drill uses only local temporary directories and private governance snapshots. It does not upload a project, access Baidu Netdisk, or require real credentials. `snapshot` and `rollback_snapshot` in the output are for local review only.

## External backup restore drill

Use this command to perform a real backup, `restic check`, restore, and content-hash comparison in a temporary local restic repository.

```powershell
python scripts/gov.py backup restic-drill --restic C:\path\to\restic.exe --json
```

The resolver checks the explicit `--restic` path, then `PATH`, then `~/.codex/tools/restic/<version>`. A missing binary returns an installation hint without touching project data.

A production restic repository still needs a separate quarterly backup drill. Record the target snapshot, restore directory, verification result, and failed-rollback result. A mirror comparison or successful backup command is not a substitute for a restore drill.

## Pass conditions

- Initialization and rollback exit with code 0.
- The snapshot inventory check passes.
- The temporary directory contains no governance files after rollback.
- A failure keeps the local snapshot and never deletes the user's original files.
