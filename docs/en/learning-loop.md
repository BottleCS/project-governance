# Error, solution, practice, and review loop

**Languages:** [English](learning-loop.md) · [简体中文](../zh-CN/learning-loop.md)






`scripts/learning_loop.py` connects the error ledger, proposed solution, real practice, confidence, and review into one auditable chain.

```text
Error detected
  ?
Original problem and purpose
  ?
Candidate solution
  ?
Real-scenario practice
  ?
Compare expected and actual
  ?
Raise or lower confidence
  ?
Review and next step
```

## Unified commands

```powershell
python scripts/gov.py learn start `
  --id encoding-boundary `
  --purpose "Keep documentation readable" `
  --original-problem "Windows output may become mojibake" `
  --solution "Fix UTF-8 boundaries" `
  --step "Read bytes as UTF-8" `
  --step "Run the encoding check" `
  --scope "Windows CLI"

python scripts/gov.py learn practice `
  --id encoding-boundary `
  --outcome verified `
  --expected "Documentation is readable" `
  --actual "Documentation is readable" `
  --evidence "Real document read-back and byte check passed"

python scripts/gov.py learn review --id encoding-boundary
```

## State rules

- A successful practice raises confidence.
- A failed practice retains expected, actual, evidence, and repair steps.
- A failure is marked `needs-review` and does not expand scope automatically.
- The same evidence cannot change confidence twice.
- One successful practice is insufficient to promote a global rule.
- The raw ledger is append-only. A resolved state is recorded as a new event.

Private events are stored in `~/.codex/governance/learning-loop.jsonl`. Project repositories keep only sanitized experience and workflows.
