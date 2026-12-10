$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
py -3.12 -m venv .player-venv
if ($LASTEXITCODE -ne 0) { throw 'Falha ao criar ambiente Python 3.12.' }
& .\.player-venv\Scripts\python.exe -m pip install -r windows/requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Falha ao instalar player.' }
