$ErrorActionPreference = 'Stop'
$exe = Join-Path $PSScriptRoot 'MegaIP.Player.exe'
if (!(Test-Path $exe)) { & (Join-Path $PSScriptRoot 'install-player.ps1') }
if (!(Test-Path (Join-Path $PSScriptRoot 'player.json'))) { throw 'Configure player.json antes de instalar o início automático.' }
$startup = [Environment]::GetFolderPath('Startup')
$shell = New-Object -ComObject WScript.Shell
$link = $shell.CreateShortcut((Join-Path $startup 'Painel Mega IP.lnk'))
$link.TargetPath = $exe
$link.WorkingDirectory = $PSScriptRoot
$link.Save()
