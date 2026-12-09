param(
    [ValidateRange(1025,65535)][int]$Port = 8040,
    [switch]$UseExistingBuild
)
$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    if (-not (Test-Path -LiteralPath '.venv/Scripts/python.exe')) {
        & py -3.14 -m venv .venv
        if ($LASTEXITCODE -ne 0) { throw 'Install CPython 3.14 and the Windows Python launcher, then run this script again.' }
    }
    $paperproofPython = (Resolve-Path -LiteralPath '.venv/Scripts/python.exe').Path
    & $paperproofPython -B -c "from importlib.metadata import distributions; installed={d.metadata['Name'].lower().replace('_','-'):d.version for d in distributions()}; pins=(line.strip().split('==',1) for line in open('requirements.lock',encoding='utf-8') if '==' in line); raise SystemExit(not all(installed.get(name.lower().replace('_','-'))==version for name,version in pins))"
    if ($LASTEXITCODE -ne 0) {
        & $paperproofPython -m pip install -r requirements.lock
        if ($LASTEXITCODE -ne 0) { throw 'Unable to install the backend dependencies.' }
    }
    if (-not $UseExistingBuild -or -not (Test-Path -LiteralPath 'dist/index.html')) {
        if (-not (Test-Path -LiteralPath 'node_modules/.bin/vite.cmd')) {
            & npm.cmd ci --no-audit --no-fund --cache ./.npm-cache
            if ($LASTEXITCODE -ne 0) { throw 'Unable to install the frontend dependencies.' }
        }
        & npm.cmd run build
        if ($LASTEXITCODE -ne 0) { throw 'The frontend build did not finish.' }
    }
    Write-Host 'Live analysis uses an installed, current Google Chrome with the browser sandbox enabled.'
    Write-Host "PaperProof is available at http://127.0.0.1:$Port/"
    & $paperproofPython -B -m uvicorn backend.server:create_app --factory --host 127.0.0.1 --port $Port --no-proxy-headers
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
