$out = $args[0]
$n = [int]$args[1]
$gap = [int]$args[2]
$ws = Split-Path -Parent $MyInvocation.MyCommand.Path
$py = 'C:\Users\Administrator\Doubao\cubase-ai\cubase-ai-bridge\.venv\Scripts\python.exe'
'{}' | Set-Content -LiteralPath "$ws\pt.json" -Encoding UTF8
$rows = @()
for ($k = 0; $k -lt $n; $k++) {
  $tj = & $py "$ws\cb.py" cubase_get_transport "$ws\pt.json" 2>&1 | Out-String
  $pos = ''
  if ($tj -match '"position"\s*:\s*"([^"]+)"') { $pos = $matches[1] }
  if ($pos -eq '' -and $tj -match '"bars"\s*:\s*(\d+)') { $pos = $matches[1] }
  $o = & 'C:\Users\Administrator\Desktop\Agent\MixAgent\daemon\mixagent.cmd' status 2>&1 | Out-String
  $act = @()
  foreach ($ln in ($o -split "`r?`n")) {
    $tok = ($ln.Trim() -split '\s+')
    $idx = [array]::IndexOf($tok, 'ON')
    if ($idx -ge 0 -and $idx + 1 -lt $tok.Count) {
      $val = 0.0
      if ([double]::TryParse($tok[$idx + 1], [ref]$val)) { $act += $val }
    }
  }
  $b = -120.0; $v = -120.0
  if ($act.Count -ge 1) { $b = $act[0] }
  if ($act.Count -ge 2) { $v = $act[1] }
  $rows += ("{0},{1},{2},{3}" -f $pos, $v, $b, [math]::Round($v - $b, 1))
  Start-Sleep -Milliseconds $gap
}
$rows | Set-Content -LiteralPath $out -Encoding UTF8
Write-Output ($rows -join ' | ')