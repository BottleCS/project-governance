# Compatibility matrix

**Languages:** [English](compatibility-matrix.md) · [简体中文](../zh-CN/compatibility-matrix.md)






| Capability | Windows | Linux | macOS | Notes |
| --- | --- | --- | --- | --- |
| Rule sync and manifest validation | Supported | Supported | Supported | Uses the Python standard library |
| Git source checks | Supported | Supported | Supported | Git must be on `PATH` |
| Workspace scan and migration | Supported | Supported | Supported | Only high-confidence, clean projects are migrated |
| PyYAML enhanced parsing | Optional | Optional | Optional | A restricted compatibility parser is used when absent |
| gitleaks | Optional | Optional | Optional | Enabled by default in CI |
| restic backup | Optional | Optional | Optional | Requires a local repository and credentials |
| pre-commit | Optional | Optional | Optional | Install it from the project template |

## Version policy

- Lab versions may iterate continuously for migration and recovery validation.
- Formal releases start at 1.0.0 and are created only after candidate tests and restore drills pass.
- A lab version change never overwrites the formal repository automatically.
