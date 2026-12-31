# Rule versions during a run

**Languages:** [English](rule-versioning.md) · [简体中文](../zh-CN/rule-versioning.md)






## Lock at startup

Every long-running task records the governance version, a digest of its rule files, and the task scope at startup. The running task continues with that snapshot during ordinary stages so that a mid-run rule change cannot silently change behavior.

## Safety checkpoints

Reload rules at stage boundaries, before recovery, before publishing, and before external operations. When an ordinary rule changes, switch at the next safety checkpoint and record the old version, new version, and affected scope.

## Immediate stop conditions

A rule change involving data loss, credentials, permissions, external uploads, releases, or recovery strategy must immediately pause the affected high-risk action. Reload the rules, create a recovery baseline, and re-verify before continuing.

## Recording requirements

Completed steps are not rewritten. If a new rule affects a completed result, add a review record with the rule versions, affected steps, review command, result, and rollback path. When a long task resumes, compare rule versions before deciding whether to continue, migrate, or rerun.
