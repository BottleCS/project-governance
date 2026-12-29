[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string[]]$Path,
    [switch]$Json
)
$ErrorActionPreference = 'Stop'
$cliArgs = @('source')
if ($Json) { $cliArgs += '--json' }
$cliArgs += '--'
foreach ($target in $Path) { $cliArgs += (Resolve-Path -LiteralPath $target).ProviderPath }
& python.exe -I -B (Join-Path $PSScriptRoot 'governance.py') @cliArgs
exit $LASTEXITCODE
