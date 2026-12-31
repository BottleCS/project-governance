# Performance and redundancy

**Languages:** [English](performance-and-redundancy.md) · [简体中文](../zh-CN/performance-and-redundancy.md)






## Performance check

```powershell
python scripts/gov.py review performance . --json
```

Performance records stay in the local private directory. Compare trends on the same environment rather than treating one run as a conclusion. Portfolio scans use bounded parallelism and retain results for other projects when one project fails.

## Redundancy check

```powershell
python scripts/gov.py review redundancy . --json
```

The redundancy check finds duplicate commands, duplicate rules, and multiple entry points for the same capability. Compatibility entry points may remain temporarily, but they must forward to the unified core instead of implementing different business logic.

## Performance principles

- Measure first and retain a baseline and timestamp.
- Read manifests and indexes before scanning source trees without a defined purpose.
- Reuse valid results, but invalidate them when manifests, rules, lock files, or dependency versions change.
- Bound parallel work so a single developer workstation does not contend for disk or Git locks.

## Current deduplication structure

- `scripts/tool_locator.py` resolves restic and gitleaks from explicit paths, `PATH`, and private installation directories. Each tool retains its `resolve_binary` function as a boundary.
- `scripts/invoke-gov.ps1` centralizes Python startup and exit-code forwarding for PowerShell compatibility. The wrapper translates arguments only.
- `scripts/redundancy.py` reports both compatibility wrappers and shared implementations. New entry points should extend the shared implementation first.
