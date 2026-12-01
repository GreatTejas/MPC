param(
    [int[]]$Sizes = @(128, 256, 512, 1024),
    [int]$Repetitions = 5,
    [int]$MaxDegree = 32
)

$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (-not (Test-Path -LiteralPath '.venv\Scripts\python.exe')) {
    throw 'Create the project environment first: python -m venv .venv; .\.venv\Scripts\python.exe -m pip install -r requirements.txt'
}
& '.venv\Scripts\python.exe' -m securegraph.compare --sizes $Sizes --repetitions $Repetitions --max-degree $MaxDegree
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
