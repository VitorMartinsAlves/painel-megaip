$ErrorActionPreference = 'Stop'
$root = Join-Path ([System.IO.Path]::GetTempPath()) ("megaip-update-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $root | Out-Null
function Stop-TestPlayer {
    Get-Process -Name 'MegaIP.Player' -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq (Join-Path $root 'MegaIP.Player.exe') } | ForEach-Object {
        if (!$_.HasExited) { Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue; $_.WaitForExit(10000) | Out-Null }
    }
}
function Run-Helper($hash, $expected) {
    $dead = Start-Process -FilePath "$env:WINDIR\System32\cmd.exe" -ArgumentList '/c exit 0' -WindowStyle Hidden -PassThru -Wait
    $helper = Start-Process -FilePath (Join-Path $root 'MegaIP.Update.exe') -ArgumentList @('--apply-update',"$($dead.Id)",$hash) -PassThru
    if (!$helper.WaitForExit(65000)) { Stop-Process -Id $helper.Id -Force; throw 'Update helper timed out' }
    if ($helper.ExitCode -ne $expected) { throw "Update helper returned $($helper.ExitCode), expected $expected" }
}
try {
    $source = Join-Path $PSScriptRoot '..\windows\MegaIP.Player.exe'
    $exe = Join-Path $root 'MegaIP.Player.exe'
    $next = Join-Path $root 'MegaIP.Player.next.exe'
    Copy-Item $source $exe
    Copy-Item $source $next
    Copy-Item $source (Join-Path $root 'MegaIP.Update.exe')
    $monitors = @{}
    for ($i=1;$i -le 13;$i++) { $monitors["test-$i"]=$i }
    @{server='http://127.0.0.1:9';interval_seconds=5;monitors=$monitors;keep_display_awake=$false} | ConvertTo-Json -Depth 4 | Set-Content (Join-Path $root 'player.json') -Encoding UTF8
    $probe = Start-Process -FilePath $next -ArgumentList '--update-probe' -PassThru -Wait
    if ($probe.ExitCode -ne 0) { throw 'Candidate preflight failed' }
    $good = (Get-FileHash $exe -Algorithm SHA256).Hash.ToLowerInvariant()
    Run-Helper $good 0
    if ((Get-FileHash $exe -Algorithm SHA256).Hash.ToLowerInvariant() -ne $good) { throw 'Wrong installed hash' }
    if (!(Test-Path (Join-Path $root 'MegaIP.Player.previous.exe'))) { throw 'Previous binary not saved' }
    $outcome = Get-Content (Join-Path $root 'update.result.json') -Raw | ConvertFrom-Json
    if ($outcome.result -ne 'applied' -or $outcome.target -ne $good -or !$outcome.at) { throw 'Success diagnostic not persisted' }
    Stop-TestPlayer
    # Compile a local failing candidate to test actual atomic rollback.
    $stub = Join-Path $root 'stub.cs'
    'class Stub { static int Main(string[] args) { return 17; } }' | Set-Content $stub -Encoding ASCII
    $csc = Join-Path $env:WINDIR 'Microsoft.NET\Framework\v4.0.30319\csc.exe'
    & $csc /nologo /target:winexe "/out:$next" $stub
    if ($LASTEXITCODE -ne 0) { throw 'Stub compilation failed' }
    $bad = (Get-FileHash $next -Algorithm SHA256).Hash.ToLowerInvariant()
    Run-Helper $bad 1
    if ((Get-FileHash $exe -Algorithm SHA256).Hash.ToLowerInvariant() -ne $good) { throw 'Rollback did not restore the original binary' }
    if ((Get-Content (Join-Path $root 'update.failed') -Raw).Trim() -ne $bad) { throw 'Failed version not blocked' }
    $outcome = Get-Content (Join-Path $root 'update.result.json') -Raw | ConvertFrom-Json
    if ($outcome.result -ne 'rolled-back' -or $outcome.target -ne $bad -or !$outcome.error) { throw 'Rollback diagnostic not persisted' }
    Write-Host 'Player swap, rollback and updater diagnostics tests passed'
} finally {
    Stop-TestPlayer
    Remove-Item $root -Recurse -Force
}
