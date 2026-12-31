# Performance optimization principles

**Languages:** [English](performance.md) · [简体中文](../zh-CN/performance.md)






## Current approach

The toolkit confirms scope before reading relevant manifests and rules. Portfolio checks use controlled parallelism only when explicitly requested and aggregate directory risks. Performance history stays private and is never used to store personal session content in a project repository.

## Optimization order

1. Remove duplicate entry points and duplicate scans.
2. Hash manifests, rule directories, and lock files.
3. Reuse read-only results for unchanged projects.
4. Expand regression tests according to the impact of a changed project.
5. Record duration, failure reasons, and recovery results to build a trend.

## Optimizations we do not make

Do not disable safety checks for speed, use a same-machine cache as a backup, treat unknown evidence as a pass, or upload and publish without confirmation.

## Measured baseline

On a Windows temporary project and the lab repository, `config validate` took about 0.6 seconds, a portfolio scan about 0.3 seconds, and the full governance suite about 15 seconds. The first two were dominated by Python startup, Git queries, and directory traversal. The full suite was dominated by test count and isolation startup. There is no evidence that parsing or file traversal currently dominates CPU time.

The core therefore remains in the Python standard library instead of being rewritten wholesale in Go or Rust. This preserves the CLI, JSON contract, Windows compatibility, and low installation cost.

## Go and Rust entry thresholds

- If portfolio scanning exceeds one second per 100 projects at the target scale, or file traversal exceeds 30% of total runtime, prototype a Go concurrent scanner first.
- If secure parsing, lock-file parsing, or large-file handling exceeds 30% of total runtime and a stronger memory-safety boundary is required, prototype a Rust parser first.
- A prototype must preserve the `gov.py` CLI and JSON contract, provide a thin Python adapter, equivalence tests, and a fallback to Python. Compare cold start, peak memory, diagnostics, and cross-platform packaging cost.
- Until a threshold is reached, prefer reducing duplicate subprocesses, reusing read-only results, and scanning by impact scope. A language replacement is accepted only with measured benefit and a rollback path.
