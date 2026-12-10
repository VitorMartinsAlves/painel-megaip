$ErrorActionPreference = 'Stop'
$exe = Join-Path $PSScriptRoot 'MegaIP.Player.exe'
if (!(Test-Path $exe)) { throw 'Executável ausente. Compile ou extraia o artefato antes de configurar o início automático.' }
if (!(Test-Path (Join-Path $PSScriptRoot 'player.json'))) { throw 'Configure player.json antes de instalar o início automático.' }
$startup = [Environment]::GetFolderPath('Startup')
$shell = New-Object -ComObject WScript.Shell
$link = $shell.CreateShortcut((Join-Path $startup 'Painel Mega IP.lnk'))
$link.TargetPath = $exe
$link.WorkingDirectory = $PSScriptRoot
$link.Save()
