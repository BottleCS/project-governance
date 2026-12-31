# Windows 终端编码与乱码
**Languages:** [简体中文](zh-CN/windows-encoding.md) · [English](en/windows-encoding.md)


## 原则

文件、Python 读写和终端边界统一使用 UTF-8。PowerShell 5.1 可以先执行 `chcp 65001`，但不能只依赖当前代码页。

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

5.1 的 `Out-File` 默认值与 PowerShell 7 不同。读取时显式使用 `-Encoding UTF8`，写入时使用无 BOM 的 `UTF8Encoding(false)`。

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

Python 使用 `encoding='utf-8'`。Windows 命令行输出的 JSON 使用 `ensure_ascii=True`，防止 PowerShell 重定向破坏非 ASCII 路径。

## 排查顺序

1. 检查文件原始字节是否为合法 UTF-8。
2. 检查 PowerShell 输入、输出和重定向编码。
3. 检查 Python `stdin`、`stdout`、`stderr` 和环境变量。
4. 检查是否使用错误代码页重复转换。

乱码通常是边界编码不一致导致的，先固定边界，再判断文件是否真的损坏。
