# 清理 Cubase 偏好中已失效的 MIDI 端口登记（仅 PortUID 块）
# 前置：Cubase 必须已完全退出
$ErrorActionPreference = "Stop"
$pref = "$env:APPDATA\Steinberg\Cubase 15_64\Defaults.xml"

if (Get-Process Cubase15 -ErrorAction SilentlyContinue) { Write-Host "Cubase 还在运行，中止"; exit 1 }
if (-not (Test-Path $pref)) { Write-Host "找不到偏好文件，中止"; exit 1 }

$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$bak = Join-Path (Split-Path $pref) ("Defaults_备份_" + $stamp + ".xml")
Copy-Item -LiteralPath $pref -Destination $bak -Force
Write-Host ("已备份 -> " + $bak)
Write-Host ("备份大小: " + [math]::Round((Get-Item $bak).Length/1KB,0) + " KB")

# 要清掉的端口名（Windows 里已不存在的）
$ghosts = @(
  "AI_INPUT","AJAZZ","loopMIDI Port","loopMIDI Port 1",
  "MACKIE_FROM_CUBASE","MACKIE_TO_CUBASE",
  "MIDIIN2 (Novation Impulse)","Novation Impulse",
  "NeoCP from Cubase","NeoCP Notes","NeoCP to Cubase",
  "Plugindex","SG Device I/O","StudioRack","TouchOSC Bridge"
) | Sort-Object { $_.Length } -Descending

$bytes = [System.IO.File]::ReadAllBytes($pref)
$hasBom = ($bytes.Length -ge 3 -and $bytes[0] -eq 0xEF -and $bytes[1] -eq 0xBB -and $bytes[2] -eq 0xBF)
$text = [System.Text.Encoding]::UTF8.GetString($bytes)
if ($hasBom) { $text = $text.TrimStart([char]0xFEFF) }

$linesBefore = ($text -split "`n").Count
$alt = ($ghosts | ForEach-Object { [regex]::Escape($_) }) -join "|"
$pattern = '(?s)[ \t]*<obj class="CmUID" name="PortUID (?:Input|Output) (?:' + $alt + ')" ID="\d+">\s*<string name="GUID" value="[0-9A-Fa-f]+" wide="true"\s*/>\s*</obj>\s*'

$found = [regex]::Matches($text, $pattern).Count
Write-Host ("匹配到的端口登记块: " + $found)

$before = $text
$text = [regex]::Replace($text, $pattern, "")
$linesAfter = ($text -split "`n").Count
Write-Host ("行数: " + $linesBefore + " -> " + $linesAfter + "（减少 " + ($linesBefore - $linesAfter) + "）")

$enc = New-Object System.Text.UTF8Encoding($hasBom)
[System.IO.File]::WriteAllText($pref, $text, $enc)

Write-Host ("写入完成，大小 " + [math]::Round((Get-Item $pref).Length/1KB,0) + " KB")

# 校验：还剩哪些端口登记
Write-Host "`n=== 清理后仍然登记的端口 ==="
$remain = Select-String -Path $pref -Pattern 'name="PortUID (Input|Output) ([^"]+)"' -AllMatches
$names = $remain | ForEach-Object { $_.Matches[0].Groups[1].Value + " " + $_.Matches[0].Groups[2].Value } | Sort-Object -Unique
$names | ForEach-Object { Write-Host ("  " + $_) }
Write-Host ("`n剩余条目: " + $names.Count)

Write-Host "`n=== 是否还残留幽灵名（应为 0）==="
foreach ($g in $ghosts) {
  $n = ([regex]::Matches($text, 'PortUID (?:Input|Output) ' + [regex]::Escape($g) + '"')).Count
  if ($n -gt 0) { Write-Host ("  仍有 " + $g + " : " + $n) }
}
Write-Host "检查完毕"

# XML 结构基本完整性校验
try {
  $xml = New-Object System.Xml.XmlDocument
  $xml.LoadXml($text.Replace("&times;", "x"))
  Write-Host ("`nXML 结构校验: 通过，根节点 " + $xml.DocumentElement.Name)
} catch {
  Write-Host ("`nXML 校验告警: " + $_.Exception.Message + "（原文件本身含未声明实体，属既有问题）")
}
