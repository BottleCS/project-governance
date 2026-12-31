# Contributing

1. Create an independent branch.
2. Change rules, code, or documentation.
3. Run `python scripts/gov.py test`.
4. Run `python scripts/gov.py config validate . --json`.
5. Review the staged diff and confirm that it contains no credentials or personal information.
6. Open a pull request.

Rule and template changes must update documentation and tests together. New commands must state module boundaries, exit codes, and rollback behavior.


**Languages:** [English](CONTRIBUTING.en.md) · [简体中文](CONTRIBUTING.md)
