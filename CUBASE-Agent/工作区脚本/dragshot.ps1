. "$PSScriptRoot\guilib.ps1"
# 用法: dragshot.ps1 x y x2 y2 outPng  —— 拖动途中暂停截图（看 Cubase 数值提示），再松开
$x = [int]$args[0]; $y = [int]$args[1]; $x2 = [int]$args[2]; $y2 = [int]$args[3]; $out = $args[4]
$r = Get-CubaseRect
if (-not $r) { Write-Output 'NO_CUBASE_WINDOW'; exit 1 }
$ox = $r.Left; $oy = $r.Top
[void][G]::SetCursorPos($ox + $x, $oy + $y)
Start-Sleep -Milliseconds 80
[void][G]::mouse_event(0x0002, 0, 0, 0, [IntPtr]::Zero)
Start-Sleep -Milliseconds 80

$steps = 18
for ($i = 1; $i -le $steps; $i++) {
  $cx = [int]($x + ($x2 - $x) * $i / $steps)
  $cy = [int]($y + ($y2 - $y) * $i / $steps)
  [void][G]::SetCursorPos($ox + $cx, $oy + $cy)
  Start-Sleep -Milliseconds 25
}
Start-Sleep -Milliseconds 500
$w = $r.Right - $r.Left; $ht = $r.Bottom - $r.Top
$bmp = New-Object System.Drawing.Bitmap($w, $ht)
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($r.Left, $r.Top, 0, 0, (New-Object System.Drawing.Size($w, $ht)))
$bmp.Save($out, [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()
Write-Output ("SHOT_DURING_DRAG=" + $out)
[void][G]::mouse_event(0x0004, 0, 0, 0, [IntPtr]::Zero)
Write-Output ("DRAG " + $x + "," + $y + " -> " + $x2 + "," + $y2)