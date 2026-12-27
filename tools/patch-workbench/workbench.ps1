# ASCII only: Windows PowerShell 5.1 misreads UTF-8 scripts without a BOM.
$ErrorActionPreference = 'Stop'
$configPath = Join-Path $PSScriptRoot 'config.local.json'
$python = 'python'
if (Test-Path -LiteralPath $configPath) {
    $config = Get-Content -LiteralPath $configPath -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($config.python) { $python = $config.python }
}
[Console]::OutputEncoding = [Text.Encoding]::UTF8
& $python -B -X utf8 (Join-Path $PSScriptRoot 'workbench.py') @args
exit $LASTEXITCODE
