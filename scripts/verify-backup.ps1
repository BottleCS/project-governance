[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string[]]$Path,
    [string]$Source,
    [switch]$Json
)
$ErrorActionPreference = 'Stop'
$cliArgs = @('backup', 'verify')
if ($Source) { $cliArgs += @('--source', (Resolve-Path -LiteralPath $Source).ProviderPath) }
if ($Json) { $cliArgs += '--json' }
$cliArgs += '--'
foreach ($target in $Path) { $cliArgs += (Resolve-Path -LiteralPath $target).ProviderPath }
. (Join-Path $PSScriptRoot 'invoke-gov.ps1')
Invoke-GovCli -Arguments $cliArgs
exit $LASTEXITCODE
