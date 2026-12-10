param([switch]$Identify)
$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
$python = Join-Path (Get-Location) '.player-venv\Scripts\pythonw.exe'
if (!(Test-Path $python)) { throw 'Execute install-player.ps1 primeiro.' }
$script = Join-Path $PSScriptRoot 'player.py'
$arguments = @($script)
if ($Identify) { $arguments += '--identify' }
& $python @arguments
