[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string[]]$Path,
    [switch]$Json
)
$ErrorActionPreference = 'Stop'
$cliArgs = @('inspect', 'source')
if ($Json) { $cliArgs += '--json' }
$cliArgs += '--'
foreach ($target in $Path) { $cliArgs += (Resolve-Path -LiteralPath $target).ProviderPath }
. (Join-Path $PSScriptRoot 'invoke-gov.ps1')
Invoke-GovCli -Arguments $cliArgs
exit $LASTEXITCODE
