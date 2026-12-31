[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string[]]$Path,
    [switch]$ModulesOnly,
    [switch]$Json
)
$ErrorActionPreference = 'Stop'
$cliArgs = @('inspect', 'conflicts')
if ($ModulesOnly) { $cliArgs += '--modules-only' }
if ($Json) { $cliArgs += '--json' }
$cliArgs += '--'
foreach ($target in $Path) { $cliArgs += (Resolve-Path -LiteralPath $target).ProviderPath }
. (Join-Path $PSScriptRoot 'invoke-gov.ps1')
Invoke-GovCli -Arguments $cliArgs
exit $LASTEXITCODE
