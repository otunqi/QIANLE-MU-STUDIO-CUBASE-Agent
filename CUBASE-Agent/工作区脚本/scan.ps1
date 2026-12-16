Add-Type -AssemblyName System.Drawing
$img = [System.Drawing.Bitmap]::FromFile($args[0])
$ys = @()
for ($i = 1; $i -lt $args.Count; $i++) { $ys += [int]$args[$i] }
$y0 = 400; $y1 = 700
foreach ($x in $ys) {
  $found = @()
  for ($y = $y0; $y -le $y1; $y++) {
    if ($x -lt $img.Width -and $y -lt $img.Height) {
      $c = $img.GetPixel($x, $y)
      if ($c.R -gt 190 -and $c.G -gt 170 -and $c.B -lt 140) { $found += $y }
    }
  }
  if ($found.Count -gt 0) {
    $min = ($found | Measure-Object -Minimum).Minimum
    $max = ($found | Measure-Object -Maximum).Maximum
    Write-Output ("x=" + $x + " ymin=" + $min + " ymax=" + $max + " n=" + $found.Count)
  } else {
    Write-Output ("x=" + $x + " none")
  }
}
$img.Dispose()