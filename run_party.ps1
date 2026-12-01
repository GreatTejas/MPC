param(
    [Parameter(Mandatory = $true)][ValidateSet(1, 2, 3)][int]$Party,
    [Parameter(Mandatory = $true)][string]$Manifest
)

$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$Host.UI.RawUI.WindowTitle = "Secure Graph MPC - Party $Party"
Write-Host "PARTY $Party"
& "$PSScriptRoot\.venv\Scripts\python.exe" -m securegraph.party --party $Party --manifest $Manifest
if ($LASTEXITCODE -ne 0) {
    Write-Host "Party $Party failed with exit code $LASTEXITCODE" -ForegroundColor Red
}
