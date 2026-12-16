. "$PSScriptRoot\guilib.ps1"
Add-Type -AssemblyName System.Drawing

# args: x0 x1 yTop yBot step yZero segFrom segTo segCenter segDb gapDb outJson
$x0 = [int]$args[0]; $x1 = [int]$args[1]
$yA = [int]$args[2]; $yB = [int]$args[3]
$step = [int]$args[4]; $yZero = [int]$args[5]
$segFrom = [double]$args[6]; $segTo = [double]$args[7]
$segC = [double]$args[8]; $segDb = [double]$args[9]
$gapDb = [double]$args[10]
$outJson = $args[11]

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

# base layer: segment balance + slight peak trim (smoothed)
$base = New-Object double[] $n
for ($i = 0; $i -lt $n; $i++) {
  $x = $xs[$i]
  $v = 0.0
  if ($x -ge $segFrom -and $x -le $segTo) {
    $ratio = ($x - $segC) / (($segTo - $segFrom) / 2.0)
    $shape = 1.0 - $ratio * $ratio
    if ($shape -gt 0) { $v += $segDb * $shape }
  }
  $t = $tops[$i]
  if ($t -ge 0) {
    $over = 452 - $t
    if ($over -gt 0) { $v += [math]::Min(0.6, $over / 15.0 * 0.3) }
  }
  $base[$i] = $v
}
$sm = New-Object double[] $n
for ($i = 0; $i -lt $n; $i++) {
  $a = [math]::Max(0, $i - 2); $b = [math]::Min($n - 1, $i + 2); $s = 0.0; $c = 0
  for ($j = $a; $j -le $b; $j++) { $s += $base[$j]; $c++ }
  $sm[$i] = $s / $c
}

# gap layer: breath / mouth noise dips, narrow and not smoothed away
$tot = New-Object double[] $n
for ($i = 0; $i -lt $n; $i++) { $tot[$i] = $sm[$i] }
for ($i = 0; $i -lt $n; $i++) {
  if ($tops[$i] -lt 0) {
    if (($tot[$i] + $gapDb) -gt ($tot[$i])) { $tot[$i] = $tot[$i] + $gapDb }
    if ($i -gt 0 -and $tops[$i - 1] -lt 0) { }
    if ($i -lt ($n - 1)) {
      $half = $tot[$i] * 0.6
      if ($half -gt $tot[$i + 1]) { $tot[$i + 1] = $half }
    }
  }
}
if ($tot[0] -gt 0) { $tot[0] = 0.0 }
if ($tot[$n - 1] -gt 0) { $tot[$n - 1] = 0.0 }
for ($i = 0; $i -lt $n; $i++) { if ($tot[$i] -gt 3.2) { $tot[$i] = 3.2 } }

$pts = New-Object System.Collections.ArrayList
for ($i = 0; $i -lt $n; $i += 4) {
  $y = [int][math]::Round($yZero + $tot[$i] * 15.0)
  [void]$pts.Add([pscustomobject]@{ x = $xs[$i]; y = $y })
}
$yi = [int][math]::Round($yZero + $tot[$n - 1] * 15.0)
[void]$pts.Add([pscustomobject]@{ x = $xs[$n - 1]; y = $yi })

$json = ConvertTo-Json -InputObject @($pts) -Depth 3 -Compress
Set-Content -LiteralPath $outJson -Value $json -Encoding UTF8

Write-Output ("pts=" + $pts.Count + " maxDb=" + [math]::Round(($tot | Measure-Object -Maximum).Maximum, 2))
$show = @()
for ($i = 0; $i -lt $n; $i += 12) { $show += ("x=" + $xs[$i] + "/" + [math]::Round($tot[$i], 1)) }
Write-Output ($show -join ' ')