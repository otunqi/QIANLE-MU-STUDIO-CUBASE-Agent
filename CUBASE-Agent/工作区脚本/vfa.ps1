Add-Type -AssemblyName System.Drawing
$p = $args[0]
$bmp = New-Object System.Drawing.Bitmap($p)
$w = $bmp.Width; $h = $bmp.Height
$rt = New-Object System.Drawing.Rectangle(0, 0, $w, $h)
$data = $bmp.LockBits($rt, [System.Drawing.Imaging.ImageLockMode]::ReadOnly, [System.Drawing.Imaging.PixelFormat]::Format24bppRgb)
$stride = $data.Stride
$bytes = New-Object byte[] ($stride * $h)
[System.Runtime.InteropServices.Marshal]::Copy($data.Scan0, $bytes, 0, $bytes.Length)
$bmp.UnlockBits($data)
$bmp.Dispose()

function Get-Px($x, $y) {
  $i = $y * $stride + $x * 3
  return @($bytes[$i + 2], $bytes[$i + 1], $bytes[$i])
}

# event top: first row (160..260) where a red pixel appears in x 400..1000
$top = -1
for ($y = 150; $y -lt 300; $y++) {
  $cnt = 0
  for ($x = 400; $x -le 1000; $x += 10) {
    $c = Get-Px $x $y
    if ($c[0] -gt 110 -and ($c[0] - $c[1]) -gt 45) { $cnt++ }
  }
  if ($cnt -gt 20) { $top = $y; break }
}
# event bottom
$bot = -1
for ($y = 320; $y -gt 260; $y--) {
  $cnt = 0
  for ($x = 400; $x -le 1000; $x += 10) {
    $c = Get-Px $x $y
    if ($c[0] -gt 90 -and ($c[0] - $c[1]) -gt 25) { $cnt++ }
  }
  if ($cnt -gt 10) { $bot = $y; break }
}
Write-Output ("eventTop=$top eventBot=$bot height=" + ($bot - $top))

$out = @()
for ($x = 330; $x -le 1120; $x += 30) {
  $lineY = -1
  for ($y = ($top - 2); $y -lt $bot; $y++) {
    $c = Get-Px $x $y
    if ($c[0] -gt 195 -and $c[1] -gt 180 -and $c[2] -lt 190) { $lineY = $y; break }
  }
  $peakY = -1
  for ($y = ($top - 2); $y -lt $bot; $y++) {
    $c = Get-Px $x $y
    if ($c[0] -gt 150 -and $c[1] -lt 90 -and ($c[0] - $c[1]) -gt 80) { $peakY = $y; break }
  }
  $rel = ''
  if ($lineY -gt 0 -and $top -gt 0) { $rel = [math]::Round(($lineY - $top) / ($bot - $top) * 100, 1) }
  $out += ("x=$x line=$lineY peak=$peakY rel%=$rel")
}
Write-Output ($out -join "`n")