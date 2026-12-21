# Pure geometry mapping. No display configuration is changed.
function Get-MegaIPMapping {
    param([Parameter(Mandatory=$true)][object[]]$Screens)
    if ($Screens.Count -ne 13) { throw "Esperadas 13 saídas independentes; detectadas $($Screens.Count). Nenhuma configuração de vídeo será modificada." }
    $names = @($Screens | ForEach-Object { $_.DeviceName } | Select-Object -Unique)
    if ($names.Count -ne 13) { throw 'Identificadores de vídeo duplicados.' }
    $large = @($Screens | Where-Object { $_.Bounds.Width -eq 3840 -and $_.Bounds.Height -eq 2160 })
    $small = @($Screens | Where-Object { $_.Bounds.Width -eq 1920 -and $_.Bounds.Height -eq 1080 })
    if ($large.Count -ne 1 -or $small.Count -ne 12) { throw 'Resoluções não correspondem a 12 telas 1080p e uma 4K. Confira a topologia sem alterar o Windows.' }
    $ordered = @($small | Sort-Object @{Expression={$_.Bounds.Y}}, @{Expression={$_.Bounds.X}})
    $ids = @(4,8,9,6,5,10,7,12,3,2,11,13)
    $mapping = @{}
    $mapping[$large[0].DeviceName] = 1
    $previousY = $null
    $columns = @()
    for ($r=0; $r -lt 3; $r++) {
        $row = @($ordered[($r*4)..($r*4+3)] | Sort-Object @{Expression={$_.Bounds.X}})
        $y = $row[0].Bounds.Y
        if ($null -ne $previousY -and [Math]::Abs(($y-$previousY)-1080) -gt 108) { throw 'Linhas da grade não reconhecidas.' }
        $previousY = $y
        for ($c=0; $c -lt 4; $c++) {
            $b = $row[$c].Bounds
            if ([Math]::Abs($b.Y-$y) -gt 108) { throw 'Monitores não estão em uma grade de três linhas.' }
            if ($c -gt 0 -and [Math]::Abs(($b.X-$row[$c-1].Bounds.X)-1920) -gt 192) { throw 'Colunas da grade não reconhecidas.' }
            if ($r -eq 0) { $columns += $b.X }
            elseif ([Math]::Abs($b.X-$columns[$c]) -gt 192) { throw 'Colunas desalinhadas.' }
            $mapping[$row[$c].DeviceName] = $ids[$r*4+$c]
        }
    }
    $right = ($small | ForEach-Object { $_.Bounds.Right } | Measure-Object -Maximum).Maximum
    $left = ($small | ForEach-Object { $_.Bounds.X } | Measure-Object -Minimum).Minimum
    $top = ($small | ForEach-Object { $_.Bounds.Y } | Measure-Object -Minimum).Minimum
    $big = $large[0].Bounds
    $above = ([Math]::Abs($big.Bottom-$top) -le 216) -and ([Math]::Abs(($big.X+$big.Width/2)-(($left+$right)/2)) -le 192)
    $legacy = $big.X -ge ($right-10)
    if (!$above -and !$legacy) { throw 'Tela 4K deve estar centralizada acima da grade ou na disposicao legada a direita.' }
    return $mapping
}

# Windows PowerShell 5.1 coerces a null string parameter to an empty path.
# Supply a real backup path for File.Replace and retain the prior config.
function Save-MegaIPConfig {
    param([Parameter(Mandatory=$true)][string]$Path,[Parameter(Mandatory=$true)]$Config)
    $Path = [System.IO.Path]::GetFullPath($Path)
    $temp = "$Path.$([Guid]::NewGuid().ToString('N')).tmp"
    $backup = "$Path.bak"
    try {
        $json = $Config | ConvertTo-Json -Depth 5
        [System.IO.File]::WriteAllText($temp,$json,(New-Object System.Text.UTF8Encoding($false)))
        if ([System.IO.File]::Exists($Path)) { [System.IO.File]::Replace($temp,$Path,$backup) }
        else { [System.IO.File]::Move($temp,$Path) }
    } finally {
        if ([System.IO.File]::Exists($temp)) { [System.IO.File]::Delete($temp) }
    }
}
