$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
$python = Join-Path (Get-Location) '.venv\Scripts\python.exe'
if (!(Test-Path $python) -or !(Test-Path 'frontend\node_modules')) {
    throw 'Install dependencies first; see README.md.'
}
$backend = Start-Process -FilePath $python -ArgumentList '-m','uvicorn','app.main:app','--app-dir','backend','--host','127.0.0.1','--port','8000' -PassThru -NoNewWindow
try { npm --prefix frontend run dev }
finally { if (!$backend.HasExited) { Stop-Process -Id $backend.Id } }
