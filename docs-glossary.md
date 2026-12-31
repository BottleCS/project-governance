# Governance glossary

**Languages:** [简体中文](docs-glossary.md) · [English](docs-glossary.en.md)


- **CI** means continuous integration. Every push or pull request runs the same checks automatically, reducing the chance that a broken change reaches the main branch.
- **Smoke test** is a short test of the most important path, such as starting the service and completing one core operation. It quickly detects a completely unusable build.
- **unittest** is Python's standard-library testing framework. It needs no extra package and gives this governance repository a reliable baseline.
- **本地 HEAD** is the commit currently checked out in the local repository. It identifies the exact code being tested or backed up.
- **gitleaks** scans Git history and working files for credentials such as tokens and private keys. It prevents secrets from entering the repository.
- **泄露** means sensitive information becomes accessible to an unauthorized person or system, including by committing a token into source code.
- **规则漂移** means a project gradually differs from the approved global rules, often because files were copied once and never synchronized.
- **薄适配层** means a small local wrapper around mature tools. It connects project-specific rules and safety checks without reimplementing GitHub, Git, CI, or backup systems.
