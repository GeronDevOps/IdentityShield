$ErrorActionPreference = 'Stop'
$python = Join-Path $PSScriptRoot '../.venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'Falta .venv/Scripts/python.exe. Consulta los requisitos de Windows en README.md.'
}
& $python (Join-Path $PSScriptRoot 'windows_lab.py') start
exit $LASTEXITCODE
