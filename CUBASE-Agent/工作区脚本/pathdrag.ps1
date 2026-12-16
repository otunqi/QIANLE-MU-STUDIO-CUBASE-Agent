. "$PSScriptRoot\guilib.ps1"
# 用法: pathdrag.ps1 path.json [outPng]
$pathFile = $args[0]
$out = if ($args.Count -gt 1) { $args[1] } else { '' }
$pts = Get-Content -Raw -LiteralPath $pathFile | ConvertFrom-Json
$r = Get-CubaseRect
if (-not $r) { Write-Output 'NO_CUBASE_WINDOW'; exit 1 }
$ox = $r.Left; $oy = $r.Top

$first = $pts[0]
[void][G]::SetCursorPos($ox + [int]$first.x, $oy + [int]$first.y)
Start-Sleep -Milliseconds 150
[void][G]::mouse_event(0x0002, 0, 0, 0, [IntPtr]::Zero)
Start-Sleep -Milliseconds 200

for ($i = 1; $i -lt $pts.Count; $i++) {
  $x0 = [double]$pts[$i-1].x; $y0 = [double]$pts[$i-1].y
  $x1 = [double]$pts[$i].x;   $y1 = [double]$pts[$i].y
  $dist = [math]::Sqrt(($x1-$x0)*($x1-$x0) + ($y1-$y0)*($y1-$y0))
  $n = [int][math]::Max(2, [math]::Ceiling($dist / 6.0))
  for ($k = 1; $k -le $n; $k++) {
    $cx = [int]($x0 + ($x1-$x0) * $k / $n)
    $cy = [int]($y0 + ($y1-$y0) * $k / $n)
    [void][G]::SetCursorPos($ox + $cx, $oy + $cy)
    Start-Sleep -Milliseconds 12
  }
}

Start-Sleep -Milliseconds 200
if ($out) {
  $w = $r.Right - $r.Left; $ht = $r.Bottom - $r.Top
  $bmp = New-Object System.Drawing.Bitmap($w, $ht)
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  $g.CopyFromScreen($r.Left, $r.Top, 0, 0, (New-Object System.Drawing.Size($w, $ht)))
  $bmp.Save($out, [System.Drawing.Imaging.ImageFormat]::Png)
  $g.Dispose(); $bmp.Dispose()
  Write-Output ("SHOT=" + $out)
}
[void][G]::mouse_event(0x0004, 0, 0, 0, [IntPtr]::Zero)
Write-Output ("PATH_DONE points=" + $pts.Count)