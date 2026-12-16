Add-Type -AssemblyName System.Drawing
$p = $args[0]
$bmp = New-Object System.Drawing.Bitmap($p)
$w = $bmp.Width; $h = $bmp.Height
$rt = New-Object System.Drawing.Rectangle(0, 0, $w, $h)
$d = $bmp.LockBits($rt, [System.Drawing.Imaging.ImageLockMode]::ReadOnly, [System.Drawing.Imaging.PixelFormat]::Format24bppRgb)
$stride = $d.Stride
$bytes = New-Object byte[] ($stride * $h)
[System.Runtime.InteropServices.Marshal]::Copy($d.Scan0, $bytes, 0, $bytes.Length)
$bmp.UnlockBits($d); $bmp.Dispose()

$minX = $w; $maxX = 0; $minY = $h; $maxY = 0
for ($y = 0; $y -lt $h; $y += 3) {
  for ($x = 0; $x -lt $w; $x += 3) {
    $i = $y * $stride + $x * 3
    $b = $bytes[$i]; $g = $bytes[$i + 1]; $r = $bytes[$i + 2]
    if ($r -gt 150 -and $g -lt 80 -and $b -lt 80) {
      if ($x -lt $minX) { $minX = $x }
      if ($x -gt $maxX) { $maxX = $x }
      if ($y -lt $minY) { $minY = $y }
      if ($y -gt $maxY) { $maxY = $y }
    }
  }
}
Write-Output ("size=" + $w + "x" + $h + " redBox x=" + $minX + ".." + $maxX + " y=" + $minY + ".." + $maxY)

# yellow envelope line inside that box
$res = @()
for ($x = $minX; $x -le $maxX; $x += 40) {
  $yy = -1
  for ($y = $minY; $y -le $maxY; $y++) {
    $i = $y * $stride + $x * 3
    $b = $bytes[$i]; $g = $bytes[$i + 1]; $r = $bytes[$i + 2]
    if ($r -gt 225 -and $g -gt 200 -and $b -lt 175) { $yy = $y; break }
  }
  $res += ("${x}=$yy")
}
Write-Output ($res -join ' ')