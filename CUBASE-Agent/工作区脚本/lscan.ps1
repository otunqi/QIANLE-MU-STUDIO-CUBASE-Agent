Add-Type -AssemblyName System.Drawing
$p = $args[0]; $x0 = [int]$args[1]; $x1 = [int]$args[2]; $st = [int]$args[3]
$bmp = New-Object System.Drawing.Bitmap($p)
$w = $bmp.Width; $h = $bmp.Height
$rt = New-Object System.Drawing.Rectangle(0, 0, $w, $h)
$d = $bmp.LockBits($rt, [System.Drawing.Imaging.ImageLockMode]::ReadOnly, [System.Drawing.Imaging.PixelFormat]::Format24bppRgb)
$stride = $d.Stride
$bytes = New-Object byte[] ($stride * $h)
[System.Runtime.InteropServices.Marshal]::Copy($d.Scan0, $bytes, 0, $bytes.Length)
$bmp.UnlockBits($d); $bmp.Dispose()
$res = @()
for ($x = $x0; $x -le $x1; $x += $st) {
  $y = -1
  for ($yy = 255; $yy -lt 520; $yy++) {
    $i = $yy * $stride + $x * 3
    $b = $bytes[$i]; $g = $bytes[$i + 1]; $r = $bytes[$i + 2]
    if ($r -gt 200 -and $g -gt 185 -and $b -lt 170) { $y = $yy; break }
  }
  $res += ("${x}=$y")
}
Write-Output ($res -join ' ')

