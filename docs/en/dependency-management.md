# Dependency management

**Languages:** [English](dependency-management.md) · [简体中文](../zh-CN/dependency-management.md)






## Goal

Dependency management must preserve reproducibility, safe updates, and low maintenance cost. Core governance commands use the Python standard library. Test and scanning tools are optional extensions.

## Recommended layers

1. Put direct dependencies in `requirements-test.in` and list only packages the project explicitly uses.
2. Put resolved, pinned versions in `requirements-test.txt`, commit the file, and install it in CI.
3. Let Dependabot or Renovate submit grouped dependency updates. Do not change production code directly through an update bot.
4. Run the full tests, smoke checks, and secret scan when a direct dependency or lock file changes.
5. Record the reason and scope of an incompatibility or false positive. Do not keep an old version indefinitely without an explanation.

## This repository

- Core commands use only the Python standard library.
- `PyYAML` is an optional enhancement. Without it, a restricted standard-library YAML compatibility parser is used.
- `requirements-test.in` is the direct test dependency list.
- `requirements-test.txt` is the pinned list used by CI.
- `pre-commit` is pinned in the test lock and the same hooks run locally and in CI.
- Dependency directories, virtual environments, build outputs, and caches are not committed.

## Update flow

```powershell
python scripts/check_dependencies.py --json
python -m unittest discover -s tests -p 'test_*.py' -v
python scripts/gov.py config validate . --json
```

With pip-tools, edit `.in` first and run `pip-compile` to generate the pinned file. With uv, commit `uv.lock` and verify that it has not drifted in CI. Pick one locking tool per project so two resolvers do not produce conflicting results.

## Security boundary

- Never commit tokens, passwords, private keys, `.env` files, or credential caches.
- Record the scanner and database versions with dependency-scan results. A zero result from one scanner is not proof of absolute safety.
- Check maintenance status, license, platform support, and offline behavior before adding an external dependency.
- Store large files and experiment data in separate object storage or a DVC-style solution instead of the source repository.
