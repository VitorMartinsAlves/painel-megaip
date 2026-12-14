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
Write-Host 'Automatic mapping tests passed'
