. "$PSScriptRoot\guilib.ps1"
# 用法: click.ps1 x y           单击（窗口内坐标）
#       click.ps1 x y drag x2 y2 [步数]
$x = [int]$args[0]; $y = [int]$args[1]
$r = Get-CubaseRect
if (-not $r) { Write-Output 'NO_CUBASE_WINDOW'; exit 1 }
$ox = $r.Left; $oy = $r.Top
[void][G]::SetCursorPos($ox + $x, $oy + $y)
Start-Sleep -Milliseconds 60

if ($args.Count -ge 5 -and $args[2] -eq 'drag') {
  $x2 = [int]$args[3]; $y2 = [int]$args[4]
  $steps = if ($args.Count -ge 6) { [int]$args[5] } else { 24 }
  [void][G]::mouse_event(0x0002, 0, 0, 0, [IntPtr]::Zero)
  Start-Sleep -Milliseconds 40
  for ($i = 1; $i -le $steps; $i++) {
    $cx = [int]($x + ($x2 - $x) * $i / $steps)
    $cy = [int]($y + ($y2 - $y) * $i / $steps)
    [void][G]::SetCursorPos($ox + $cx, $oy + $cy)
    Start-Sleep -Milliseconds 18
  }
  Start-Sleep -Milliseconds 60
  [void][G]::mouse_event(0x0004, 0, 0, 0, [IntPtr]::Zero)
  Write-Output ("DRAG " + $x + "," + $y + " -> " + $x2 + "," + $y2)
} else {
  [void][G]::mouse_event(0x0002, 0, 0, 0, [IntPtr]::Zero)
  Start-Sleep -Milliseconds 40
  [void][G]::mouse_event(0x0004, 0, 0, 0, [IntPtr]::Zero)
  Write-Output ("CLICK " + $x + "," + $y)
}
Write-Output ("ORIGIN=" + $ox + "," + $oy)