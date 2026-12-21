param(
    [string]$Server = 'http://192.168.99.150:8080',
    [switch]$NoStart,
    [switch]$NoAutostart,
    [switch]$Remap
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'setup-mapping.ps1')
$validatedServer = $null
$topology = ''
function Write-SetupEvent([string]$level,[string]$message) {
    try {
        $message = ($message -replace '[\r\n\t]', ' ')
        $message = $message.Substring(0,[Math]::Min(500,$message.Length))
        $dir = Join-Path $env:LOCALAPPDATA 'MegaIP'
        New-Item -ItemType Directory -Path $dir -Force | Out-Null
        $log = Join-Path $dir 'setup.log'
        if ((Test-Path $log) -and (Get-Item $log).Length -gt 131072) { Remove-Item $log -Force }
        Add-Content -Path $log -Value "$(Get-Date -Format s) [$level] $message" -Encoding UTF8
    } catch {}
    if ($validatedServer) {
        try {
            $event = @{id=[Guid]::NewGuid().ToString('N');level=$level;component='installer';message=$message;at=[long](([DateTime]::UtcNow-[DateTime]'1970-01-01').TotalSeconds)}
            $body = @{client=$env:COMPUTERNAME;events=@($event)} | ConvertTo-Json -Depth 4 -Compress
            $req = [System.Net.HttpWebRequest]::Create("$validatedServer/api/player/events")
            $req.Method='POST'; $req.ContentType='application/json'; $req.Proxy=$null; $req.Timeout=2000; $req.ReadWriteTimeout=2000; $req.AllowAutoRedirect=$false
            $bytes=[Text.Encoding]::UTF8.GetBytes($body); $req.ContentLength=$bytes.Length
            $stream=$req.GetRequestStream()
            try { $stream.Write($bytes,0,$bytes.Length) } finally { $stream.Dispose() }
            $res=$req.GetResponse(); $res.Dispose()
        } catch {}
    }
}
try {
$exe = Join-Path $PSScriptRoot 'MegaIP.Player.exe'
$configPath = Join-Path $PSScriptRoot 'player.json'
if (!(Test-Path $exe)) { throw 'Extraia todos os arquivos do pacote do player antes de instalar.' }
$old = $null
if (Test-Path $configPath) { $old = Get-Content $configPath -Raw | ConvertFrom-Json }
if ($old -and !$PSBoundParameters.ContainsKey('Server')) { $Server = $old.server }
$uri = $null
if (![Uri]::TryCreate($Server,[UriKind]::Absolute,[ref]$uri) -or $uri.Scheme -notin @('http','https') -or $uri.UserInfo -or $uri.AbsolutePath -ne '/' -or $uri.Query -or $uri.Fragment) { throw 'Informe somente http(s)://IP:porta.' }
$Server = $uri.GetLeftPart([UriPartial]::Authority)
$validatedServer = $Server
Write-Host "Verificando servidor $Server ..."
$request = [System.Net.HttpWebRequest]::Create("$Server/healthz")
$request.Proxy = $null
$request.Timeout = 15000
$request.ReadWriteTimeout = 15000
$request.AllowAutoRedirect = $false
$response = $request.GetResponse()
try {
    $reader = New-Object System.IO.StreamReader($response.GetResponseStream())
    try { $health = $reader.ReadToEnd() | ConvertFrom-Json } finally { $reader.Dispose() }
    if (!$health.ok) { throw 'Servidor indisponível.' }
} finally { $response.Dispose() }
# Ask for physical pixel coordinates without modifying any display mode.
try {
    Add-Type -TypeDefinition 'using System.Runtime.InteropServices; public static class MegaIPSetupDpi { [DllImport("shcore.dll")] public static extern int SetProcessDpiAwareness(int value); [DllImport("user32.dll")] public static extern bool SetProcessDPIAware(); }'
    try { [void][MegaIPSetupDpi]::SetProcessDpiAwareness(2) } catch { [void][MegaIPSetupDpi]::SetProcessDPIAware() }
} catch { Write-Warning 'Não foi possível solicitar coordenadas físicas; as resoluções serão verificadas.' }
Add-Type -AssemblyName System.Windows.Forms
$screens = @([System.Windows.Forms.Screen]::AllScreens)
$mode = if ($old -and !$Remap -and $old.mode) { $old.mode } elseif ($screens.Count -eq 13) { 'wall' } else { 'standalone' }
$mapping = @{}
$topology = ($screens | ForEach-Object { "$($_.DeviceName):$($_.Bounds.X),$($_.Bounds.Y),$($_.Bounds.Width)x$($_.Bounds.Height)" }) -join ';'
if ($mode -eq 'wall' -and $old -and !$Remap) {
    $saved = @{}
    foreach ($property in $old.monitors.PSObject.Properties) { $saved[$property.Name] = [int]$property.Value }
    if ($screens.Count -ne 13 -or $saved.Count -ne 13 -or @($screens | Where-Object { !$saved.ContainsKey($_.DeviceName) }).Count -or (@($saved.Values | Sort-Object) -join ',') -ne ((1..13) -join ',')) { throw 'Mapeamento salvo não corresponde às saídas atuais. Revise ou execute com -Remap.' }
    $mapping = $saved
} elseif ($mode -eq 'wall') { $mapping = Get-MegaIPMapping -Screens $screens }
Write-Host 'Mapeamento detectado:'
$mapping.GetEnumerator() | Sort-Object Value | Format-Table Name,Value -AutoSize | Out-Host
$interval = if ($old -and $old.interval_seconds -ge 3 -and $old.interval_seconds -le 120) { [int]$old.interval_seconds } else { 5 }
$awake = if ($old -and $null -ne $old.keep_display_awake) { [bool]$old.keep_display_awake } else { $true }
# Never stop an unrelated process or replace a configuration before validation.
if (!$NoStart -and @(Get-Process -Name 'MegaIP.Player' -ErrorAction SilentlyContinue).Count) { throw 'Player já está aberto. Pressione ESC nele antes de executar a instalação novamente.' }
$autoUpdate = if ($old -and $null -ne $old.auto_update) { [bool]$old.auto_update } else { $true }
$config = [ordered]@{server=$Server;mode=$mode;interval_seconds=$interval;monitors=$mapping;keep_display_awake=$awake;auto_update=$autoUpdate}
Save-MegaIPConfig -Path $configPath -Config $config
if (!$NoAutostart) { & (Join-Path $PSScriptRoot 'install-autostart.ps1') }
if (!$NoStart) { Start-Process -FilePath $exe -WorkingDirectory $PSScriptRoot }
Write-Host 'Instalação concluída. Nenhum modo de exibição foi alterado.'

Write-SetupEvent 'info' "Instalacao concluida: $mode; $($screens.Count) telas; $topology"
} catch {
    Write-SetupEvent 'error' "Instalacao interrompida: $($_.Exception.Message); $topology"
    throw
}
