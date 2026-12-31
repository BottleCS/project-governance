function Invoke-GovCli {
    [CmdletBinding()]
    param([Parameter(Mandatory=$true)][string[]]$Arguments)

    & python.exe -X utf8 -I -B (Join-Path $PSScriptRoot 'gov.py') @Arguments
}
