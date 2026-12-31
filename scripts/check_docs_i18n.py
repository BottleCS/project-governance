"""Validate the bilingual documentation layout without translating content automatically."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re


def code_fence_count(text: str) -> int:
    return len(re.findall(r"^```", text, flags=re.MULTILINE))


def scan(root: Path) -> dict:
    root = Path(root).resolve()
    en_dir = root / "docs" / "en"
    zh_dir = root / "docs" / "zh-CN"
    errors: list[str] = []
    warnings: list[str] = []

    for path in [root / "README.md", root / "README.zh-CN.md", root / "CONTRIBUTING.md", root / "CONTRIBUTING.en.md", root / "SECURITY.md", root / "SECURITY.en.md", root / "CHANGELOG.md", root / "CHANGELOG.en.md", root / "docs-glossary.md", root / "docs-glossary.en.md", root / "docs" / "README.md", root / "docs" / "README.zh-CN.md"]:
        if not path.is_file():
            errors.append(f"missing language entry point: {path.relative_to(root)}")
        else:
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                errors.append(f"not valid UTF-8: {path.relative_to(root)}")
                continue
            if "**Languages:**" not in text:
                errors.append(f"missing language switcher: {path.relative_to(root)}")
            if "\ufffd" in text:
                errors.append(f"replacement character found: {path.relative_to(root)}")

    en_files = {p.name for p in en_dir.glob("*.md")} if en_dir.is_dir() else set()
    zh_files = {p.name for p in zh_dir.glob("*.md")} if zh_dir.is_dir() else set()
    if not en_files:
        errors.append("docs/en has no Markdown files")
    if not zh_files:
        errors.append("docs/zh-CN has no Markdown files")
    for name in sorted(en_files - zh_files):
        errors.append(f"missing Simplified Chinese document: {name}")
    for name in sorted(zh_files - en_files):
        errors.append(f"missing English document: {name}")

    pairs = []
    for name in sorted(en_files & zh_files):
        en_path = en_dir / name
        zh_path = zh_dir / name
        try:
            en_text = en_path.read_text(encoding="utf-8")
            zh_text = zh_path.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            errors.append(f"invalid UTF-8 in language pair {name}: {exc}")
            continue
        if not en_text.strip() or not zh_text.strip():
            errors.append(f"empty language document: {name}")
        if code_fence_count(en_text) != code_fence_count(zh_text):
            errors.append(f"code fence count differs: {name}")
        if "**Languages:**" not in en_text or "**Languages:**" not in zh_text:
            errors.append(f"missing pair switcher: {name}")
        if "\ufffd" in en_text or "\ufffd" in zh_text:
            errors.append(f"replacement character found in pair: {name}")
        pairs.append(name)

    # Check relative Markdown links in the localized tree and entry points.
    link_files = [root / "README.md", root / "README.zh-CN.md", root / "CONTRIBUTING.md", root / "CONTRIBUTING.en.md", root / "SECURITY.md", root / "SECURITY.en.md", root / "CHANGELOG.md", root / "CHANGELOG.en.md", root / "docs-glossary.md", root / "docs-glossary.en.md", root / "docs" / "README.md", root / "docs" / "README.zh-CN.md", *en_dir.glob("*.md"), *zh_dir.glob("*.md")]
    for path in link_files:
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        for target in re.findall(r"\[[^\]]+\]\(([^)]+)\)", text):
            if target.startswith(("http://", "https://", "#", "mailto:")):
                continue
            target = target.split("#", 1)[0]
            if target and not (path.parent / target).resolve().exists():
                errors.append(f"broken relative link: {path.relative_to(root)} -> {target}")

    # `?` is valid in prose and URLs, but a run of question marks is a strong
    # signal that a Windows encoding conversion replaced Chinese text.
    marker_files = [root / "README.md", root / "README.zh-CN.md", root / "CONTRIBUTING.md", root / "CONTRIBUTING.en.md", root / "SECURITY.md", root / "SECURITY.en.md", root / "CHANGELOG.md", root / "CHANGELOG.en.md", root / "docs-glossary.md", root / "docs-glossary.en.md", root / "docs" / "README.md", root / "docs" / "README.zh-CN.md", *en_dir.glob("*.md"), *zh_dir.glob("*.md")]
    for path in marker_files:
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        if re.search(r"\?{3,}", text):
            warnings.append(f"possible mojibake marker: {path.relative_to(root)}")

    return {
        "status": "failed" if errors else "passed",
        "root": str(root),
        "english_documents": len(en_files),
        "chinese_documents": len(zh_files),
        "paired_documents": len(pairs),
        "errors": errors,
        "warnings": warnings,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate English and Simplified Chinese documentation parity")
    parser.add_argument("root", nargs="?", default=".")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = scan(Path(args.root))
    if args.json:
        print(json.dumps(result, ensure_ascii=True, indent=2))
    elif result["status"] == "passed":
        print("documentation language parity passed")
    else:
        for error in result["errors"]:
            print(f"error: {error}")
        for warning in result["warnings"]:
            print(f"warning: {warning}")
    return 0 if result["status"] == "passed" else 2


if __name__ == "__main__":
    raise SystemExit(main())
