param([switch]$Identify)
$ErrorActionPreference = 'Stop'
$exe = Join-Path $PSScriptRoot 'MegaIP.Player.exe'
$source = Join-Path $PSScriptRoot 'Player.cs'
$updater = Join-Path $PSScriptRoot 'Updater.cs'
$media = Join-Path $PSScriptRoot 'Media.cs'
$performance = Join-Path $PSScriptRoot 'Performance.cs'
if (!(Test-Path $exe) -or ((Test-Path $source) -and (Get-Item $source).LastWriteTimeUtc -gt (Get-Item $exe).LastWriteTimeUtc) -or ((Test-Path $updater) -and (Get-Item $updater).LastWriteTimeUtc -gt (Get-Item $exe).LastWriteTimeUtc) -or ((Test-Path $media) -and (Get-Item $media).LastWriteTimeUtc -gt (Get-Item $exe).LastWriteTimeUtc) -or ((Test-Path $performance) -and (Get-Item $performance).LastWriteTimeUtc -gt (Get-Item $exe).LastWriteTimeUtc)) {
    $installer = Join-Path $PSScriptRoot 'install-player.ps1'
    if (!(Test-Path $installer)) { throw 'Executável ausente. Extraia novamente o artefato completo.' }
    & $installer
}
if ($Identify) { Start-Process -FilePath $exe -ArgumentList '--identify' }
else { Start-Process -FilePath $exe }
