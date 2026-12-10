param([switch]$Identify)
$ErrorActionPreference = 'Stop'
$exe = Join-Path $PSScriptRoot 'MegaIP.Player.exe'
$source = Join-Path $PSScriptRoot 'Player.cs'
if (!(Test-Path $exe) -or ((Test-Path $source) -and (Get-Item $source).LastWriteTimeUtc -gt (Get-Item $exe).LastWriteTimeUtc)) {
    & (Join-Path $PSScriptRoot 'install-player.ps1')
}
if ($Identify) { Start-Process -FilePath $exe -ArgumentList '--identify' }
else { Start-Process -FilePath $exe }
