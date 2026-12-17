$ErrorActionPreference = 'Stop'
$framework = Join-Path $env:WINDIR 'Microsoft.NET\Framework\v4.0.30319'
$csc = Join-Path $framework 'csc.exe'
if (!(Test-Path $csc)) { throw 'Microsoft .NET Framework 4.x não encontrado.' }
$source = Join-Path $PSScriptRoot 'Player.cs'
$updater = Join-Path $PSScriptRoot 'Updater.cs'
$media = Join-Path $PSScriptRoot 'Commercials.cs'
$performance = Join-Path $PSScriptRoot 'Performance.cs'
$exe = Join-Path $PSScriptRoot 'MegaIP.Player.exe'
& $csc /nologo /target:winexe /optimize+ /codepage:65001 /platform:anycpu "/out:$exe" /reference:System.dll /reference:System.Core.dll /reference:System.Drawing.dll /reference:System.Windows.Forms.dll /reference:System.Web.Extensions.dll $source $updater $media $performance
if ($LASTEXITCODE -ne 0 -or !(Test-Path $exe)) { throw 'Falha ao compilar player nativo.' }
Write-Host "Player compilado: $exe"
