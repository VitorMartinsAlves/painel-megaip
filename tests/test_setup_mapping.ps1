$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '..\windows\setup-mapping.ps1')
Add-Type -AssemblyName System.Drawing
function Make-Screen($name,$x,$y,$w,$h) {
    [pscustomobject]@{DeviceName=$name;Bounds=(New-Object System.Drawing.Rectangle -ArgumentList $x,$y,$w,$h)}
}
$ids = @(4,8,9,6,5,10,7,12,3,2,11,13)
$screens = @(for ($i=0;$i -lt 12;$i++) {
    Make-Screen "OUTPUT-$i" ((($i % 4)*1920)-7680) (([Math]::Floor($i/4)*1080)-2160) 1920 1080
})
$screens += Make-Screen 'BIG' 0 0 3840 2160
[array]::Reverse($screens)
$m = Get-MegaIPMapping -Screens $screens
if ($m.Count -ne 13 -or $m['BIG'] -ne 1) { throw '4K mapping failed' }
for ($i=0;$i -lt 12;$i++) { if ($m["OUTPUT-$i"] -ne $ids[$i]) { throw "Wrong physical position $i" } }
$failed = $false
try { Get-MegaIPMapping -Screens $screens[0..11] | Out-Null } catch { $failed = $true }
if (!$failed) { throw 'Accepted missing screen' }
$bad = @($screens | ForEach-Object { Make-Screen $_.DeviceName $_.Bounds.X $_.Bounds.Y $_.Bounds.Width $_.Bounds.Height })
$bad[0].Bounds = New-Object System.Drawing.Rectangle -ArgumentList -12000,0,3840,2160
$failed = $false
try { Get-MegaIPMapping -Screens $bad | Out-Null } catch { $failed = $true }
if (!$failed) { throw 'Accepted unexpected layout' }
$above = @($screens | Where-Object { $_.DeviceName -ne 'BIG' })
$above += Make-Screen 'BIG' -5760 -4320 3840 2160
$m = Get-MegaIPMapping -Screens $above
if ($m.Count -ne 13 -or $m['BIG'] -ne 1) { throw 'Centered 4K mapping failed' }
for ($i=0;$i -lt 12;$i++) { if ($m["OUTPUT-$i"] -ne $ids[$i]) { throw "Wrong centered layout position $i" } }
Write-Host 'Automatic mapping tests passed'

$dir = Join-Path ([System.IO.Path]::GetTempPath()) ("megaip-config-" + [Guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $dir | Out-Null
try {
    $path = Join-Path $dir 'player.json'
    Save-MegaIPConfig -Path $path -Config @{server='http://192.168.99.150:8080';monitors=@{BIG=1};auto_update=$true}
    $original = [System.IO.File]::ReadAllText($path)
    if (!(($original | ConvertFrom-Json).auto_update)) { throw 'Config creation failed' }
    Save-MegaIPConfig -Path $path -Config @{server='http://192.168.99.150:8080';monitors=@{BIG=1};auto_update=$false}
    if ((Get-Content $path -Raw | ConvertFrom-Json).auto_update) { throw 'Config replacement failed' }
    if ([System.IO.File]::ReadAllText("$path.bak") -ne $original) { throw 'Previous config not preserved' }
    Save-MegaIPConfig -Path $path -Config @{server='http://192.168.99.150:8080';monitors=@{BIG=1};auto_update=$true}
    if (!(Get-Content $path -Raw | ConvertFrom-Json).auto_update) { throw 'Repeated config replacement failed' }
    if (@(Get-ChildItem $dir -Filter '*.tmp').Count) { throw 'Temporary file not removed' }
    Write-Host 'Config replacement tests passed'
} finally { Remove-Item $dir -Recurse -Force }
