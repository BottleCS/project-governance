# Windows terminal encoding and mojibake

**Languages:** [English](windows-encoding.md) · [简体中文](../zh-CN/windows-encoding.md)






## Principle

Use UTF-8 consistently. PowerShell 5.1 may need `chcp 65001`, but code and files should still specify encoding explicitly instead of depending on the current code page.

## PowerShell 7

```powershell
$utf8 = [System.Text.UTF8Encoding]::new($false)
[Console]::InputEncoding = $utf8
[Console]::OutputEncoding = $utf8
$OutputEncoding = $utf8
$PSDefaultParameterValues['*:Encoding'] = 'utf8'
$PSDefaultParameterValues['Out-File:Encoding'] = 'utf8'
```

## Windows PowerShell 5.1

5.1 uses different defaults for `Out-File`. Read explicitly with `-Encoding UTF8` and write with `UTF8Encoding(false)` so Python, .NET, and Git see the same bytes.

```powershell
$utf8 = [System.Text.UTF8Encoding]::new($false)
[Console]::InputEncoding = $utf8
[Console]::OutputEncoding = $utf8
$OutputEncoding = $utf8
$PSDefaultParameterValues['Out-File:Encoding'] = 'utf8'
Get-Content -Encoding UTF8 .\README.md
```

## Python CLI

```powershell
$env:PYTHONIOENCODING = 'utf-8:backslashreplace'
$env:PYTHONUTF8 = '1'
python tool.py --json
```

Use `encoding='utf-8'` for Python file I/O. Machine-readable JSON uses `ensure_ascii=True` at the Windows shell boundary so PowerShell redirection cannot corrupt non-ASCII paths. Stored documents and private records remain UTF-8 and receive byte-level checks.

## Troubleshooting order

1. Check that the original file bytes are valid UTF-8.
2. Check PowerShell input, output, and redirection encoding.
3. Check Python `stdin`, `stdout`, `stderr`, and environment variables.
4. Check whether the same text was converted repeatedly through the wrong code page.

Mojibake is usually a boundary mismatch between Unicode, Windows PowerShell 5.1, `$OutputEncoding`, `Out-File -Encoding`, and Python `PYTHONIOENCODING`. Fix the boundary first, then decide whether the file itself is damaged.
