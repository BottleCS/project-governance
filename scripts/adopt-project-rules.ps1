[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string[]]$Path,
    [Parameter(Mandatory=$true)][ValidateSet('Init','Check','Update','Rollback')][string]$Mode,
    [string]$Backup,
    [switch]$Force,
    [switch]$ModulesOnly,
    [switch]$Json
)
$ErrorActionPreference = 'Stop'
$cliArgs = @("project", $Mode.ToLowerInvariant())
if ($Force) { $cliArgs += '--force' }
if ($Backup) { $cliArgs += @('--backup', (Resolve-Path -LiteralPath $Backup).ProviderPath) }
if ($ModulesOnly) { $cliArgs += '--modules-only' }
if ($Json) { $cliArgs += '--json' }
$cliArgs += '--'
foreach ($target in $Path) { $cliArgs += (Resolve-Path -LiteralPath $target).ProviderPath }
& python.exe -I -B (Join-Path $PSScriptRoot 'gov.py') @cliArgs
exit $LASTEXITCODE
