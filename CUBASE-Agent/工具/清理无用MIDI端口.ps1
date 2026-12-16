<#
清理 Cubase 用不到的虚拟 MIDI 端口  (沐STUDIO)
保留：SMK25 三个端口 + AIBRIDGE_TO_CUBASE(输入) + AIBRIDGE_FROM_CUBASE(输出)
其余虚拟端口：隐藏 + 移出 All MIDI Inputs
必须 Cubase 已关闭，否则退出时会被内存状态覆盖。
#>

$ErrorActionPreference = 'Stop'
$cfg = Join-Path $env:APPDATA 'Steinberg\Cubase 15_64'
$defaults = Join-Path $cfg 'Defaults.xml'
$portsetup = Join-Path $cfg 'Port Setup.xml'
$backupDir = 'C:\Users\Administrator\Desktop\Agent\CUBASE-Agent\Cubase配置备份'

if (Get-Process -Name 'Cubase15','Cubase' -ErrorAction SilentlyContinue) {
    Write-Host 'Cubase 仍在运行，请先保存工程并退出后再执行。' -ForegroundColor Red
    exit 1
}

# 需要隐藏的端口（双向都隐藏）
$hidePorts = @(
    'AI_INPUT',
    'AJAZZ',
    'MACKIE_TO_CUBASE',
    'MACKIE_FROM_CUBASE',
    'NeoCP to Cubase',
    'NeoCP from Cubase',
    'NeoCP Notes',
    'Novation Impulse',
    'StudioRack',
    'SG Device I/O',
    'TouchOSC Bridge',
    'X8',
    'loopMIDI Port',
    'loopMIDI Port 1'
)
# AI 桥的反向方向（回环元凶）
$hideOneWay = @('O|Windows MIDI|AIBRIDGE_TO_CUBASE', 'I|Windows MIDI|AIBRIDGE_FROM_CUBASE')

# 需要移出 All MIDI Inputs 的端口
$excludeFromAll = @('I|Windows MIDI|AIBRIDGE_FROM_CUBASE')
foreach ($p in $hidePorts) { $excludeFromAll += "I|Windows MIDI|$p" }

if (-not (Test-Path $backupDir)) { New-Item -ItemType Directory -Path $backupDir -Force | Out-Null }
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
Copy-Item -LiteralPath $defaults  -Destination (Join-Path $backupDir "Defaults_$stamp.xml") -Force
Copy-Item -LiteralPath $portsetup -Destination (Join-Path $backupDir "PortSetup_$stamp.xml") -Force
Write-Host "已备份到 $backupDir" -ForegroundColor Green

# ---------- 1. Port Setup.xml：加 Hidden ----------
$ps = Get-Content -LiteralPath $portsetup -Raw -Encoding UTF8
$hiddenCount = 0
foreach ($p in $hidePorts) {
    foreach ($dir in @('I','O')) {
        $pat = '(?s)<item>\s*<string name="ID" value="' + [regex]::Escape("$dir|Windows MIDI|$p") + '"\s*/>.*?</item>'
        $ps = [regex]::Replace($ps, $pat, {
            param($m)
            $block = $m.Value
            if ($block -match 'name="Hidden"') { return $block }
            $script:hiddenCount++
            return ($block -replace '</item>', '   <int name="Hidden" value="1"/>' + "`r`n      </item>")
        })
    }
}
foreach ($one in $hideOneWay) {
    $pat = '(?s)<item>\s*<string name="ID" value="' + [regex]::Escape($one) + '"\s*/>.*?</item>'
    $ps = [regex]::Replace($ps, $pat, {
        param($m)
        $block = $m.Value
        if ($block -match 'name="Hidden"') { return $block }
        $script:hiddenCount++
        return ($block -replace '</item>', '   <int name="Hidden" value="1"/>' + "`r`n      </item>")
    })
}
Set-Content -LiteralPath $portsetup -Value $ps -Encoding UTF8 -NoNewline
Write-Host "Port Setup.xml 已隐藏端口块：$hiddenCount" -ForegroundColor Green

# ---------- 2. Defaults.xml：移出 All MIDI Inputs ----------
$dx = Get-Content -LiteralPath $defaults -Raw -Encoding UTF8
$pattern = '(?s)(<string name="Group" value="All MIDI Inputs"/>.*?<member name="Excluded">\s*<list name="PortIDs" type="string">)(.*?)(</list>)'
$m = [regex]::Match($dx, $pattern)
if (-not $m.Success) { Write-Host '未找到 All MIDI Inputs 节点，未改动 Defaults.xml' -ForegroundColor Yellow }
else {
    $body = $m.Groups[2].Value
    $added = 0
    foreach ($id in $excludeFromAll) {
        if ($body -notmatch [regex]::Escape('"' + $id + '"')) {
            $body += '                  <item value="' + $id + '"/>' + "`r`n"
            $added++
        }
    }
    if ($added -gt 0) {
        $new = $dx.Substring(0, $m.Groups[2].Index) + $body + $dx.Substring($m.Groups[2].Index + $m.Groups[2].Length)
        Set-Content -LiteralPath $defaults -Value $new -Encoding UTF8 -NoNewline
    }
    Write-Host "All MIDI Inputs 新增排除：$added 条" -ForegroundColor Green
}

Write-Host ''
Write-Host '完成。保留：SMK25 三端口 + AIBRIDGE_TO_CUBASE(输入) + AIBRIDGE_FROM_CUBASE(输出)' -ForegroundColor Cyan
Write-Host '如需回滚，把备份目录里最新的两个 xml 覆盖回 Cubase 15_64 目录即可。' -ForegroundColor Cyan
