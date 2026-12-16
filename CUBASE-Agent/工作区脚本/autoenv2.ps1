. "$PSScriptRoot\guilib.ps1"
Add-Type -AssemblyName System.Drawing

# args: x0 x1 yTop yBot step yZero segFrom segTo segCenter peakDb outJson
$x0 = [int]$args[0]; $x1 = [int]$args[1]
$yA = [int]$args[2]; $yB = [int]$args[3]
$step = [int]$args[4]; $yZero = [int]$args[5]
$segFrom = [double]$args[6]; $segTo = [double]$args[7]
$segC = [double]$args[8]; $peakDb = [double]$args[9]
$outJson = $args[10]

$r = Get-CubaseRect
if (-not $r) { Write-Output 'NO_CUBASE_WINDOW'; exit 1 }
$w = $r.Right - $r.Left; $h = $r.Bottom - $r.Top
$bmp = New-Object System.Drawing.Bitmap($w, $h)
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($r.Left, $r.Top, 0, 0, (New-Object System.Drawing.Size($w, $h)))
$g.Dispose()
$rt = New-Object System.Drawing.Rectangle(0, 0, $w, $h)
$data = $bmp.LockBits($rt, [System.Drawing.Imaging.ImageLockMode]::ReadOnly, [System.Drawing.Imaging.PixelFormat]::Format24bppRgb)
$stride = $data.Stride
$bytes = New-Object byte[] ($stride * $h)
[System.Runtime.InteropServices.Marshal]::Copy($data.Scan0, $bytes, 0, $bytes.Length)
$bmp.UnlockBits($data)
$bmp.Dispose()

$xs = New-Object System.Collections.ArrayList
$tops = New-Object System.Collections.ArrayList
for ($x = $x0; $x -le $x1; $x += $step) {
  $top = -1
  for ($y = $yA; $y -lt $yB; $y++) {
    $i = $y * $stride + $x * 3
    $bl = $bytes[$i]; $gr = $bytes[$i + 1]; $rd = $bytes[$i + 2]
    if ($rd -gt 110 -and ($rd - $gr) -gt 45 -and ($rd - $bl) -gt 45) { $top = $y; break }
  }
  [void]$xs.Add($x)
  [void]$tops.Add($top)
}

$n = $tops.Count
$dB = New-Object double[] $n
for ($i = 0; $i -lt $n; $i++) {
  $x = $xs[$i]
  $v = 0.0
  if ($x -ge $segFrom -and $x -le $segTo) {
    $ratio = ($x - $segC) / (($segTo - $segFrom) / 2.0)
    $shape = 1.0 - $ratio * $ratio
    if ($shape -gt 0) { $v += $peakDb * $shape }
  }
  $t = $tops[$i]
  if ($t -lt 0) {
    $v += 1.2
  } else {
    $over = 452 - $t
    if ($over -gt 0) { $v += [math]::Min(0.8, $over / 15.0 * 0.4) }
  }
  if ($v -gt 2.8) { $v = 2.8 }
  $dB[$i] = $v
}

$sm = New-Object double[] $n
for ($i = 0; $i -lt $n; $i++) {
  $a = [math]::Max(0, $i - 1); $b = [math]::Min($n - 1, $i + 1); $s = 0.0; $c = 0
  for ($j = $a; $j -le $b; $j++) { $s += $dB[$j]; $c++ }
  $sm[$i] = $s / $c
}
$sm[0] = 0.0
$sm[$n - 1] = 0.0

$pts = New-Object System.Collections.ArrayList
for ($i = 0; $i -lt $n; $i += 5) {
  $y = [int][math]::Round($yZero + $sm[$i] * 15.0)
  [void]$pts.Add([pscustomobject]@{ x = $xs[$i]; y = $y })
}
[void]$pts.Add([pscustomobject]@{ x = $xs[$n - 1]; y = [int][math]::Round($yZero + $sm[$n - 1] * 15.0) })

$json = ConvertTo-Json -InputObject @($pts) -Depth 3 -Compress
Set-Content -LiteralPath $outJson -Value $json -Encoding UTF8

Write-Output ("pts=" + $pts.Count + " maxDb=" + [math]::Round(($sm | Measure-Object -Maximum).Maximum, 2))
$show = @()
for ($i = 0; $i -lt $n; $i += 25) { $show += ("x=" + $xs[$i] + "/" + [math]::Round($sm[$i], 1)) }
Write-Output ($show -join ' ')