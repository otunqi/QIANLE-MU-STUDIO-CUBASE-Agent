. "$PSScriptRoot\guilib.ps1"
Add-Type -AssemblyName System.Drawing

# 参数：x0 x1 yTop yBot step yZero(0dB线) outJson
$x0 = [int]$args[0]; $x1 = [int]$args[1]
$yA = [int]$args[2]; $yB = [int]$args[3]
$step = [int]$args[4]; $yZero = [int]$args[5]; $outJson = $args[6]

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

$valid = @($tops | Where-Object { $_ -gt 0 } | Sort-Object)
if ($valid.Count -lt 10) { Write-Output 'NO_WAVEFORM_DETECTED'; exit 1 }
$refIdx = [int]([math]::Floor($valid.Count * 0.75))
$yRef = $valid[$refIdx]

# 生成衰减曲线（削峰不削谷，空白轻压）
$n = $tops.Count
$dB = New-Object double[] $n
for ($i = 0; $i -lt $n; $i++) {
  $t = $tops[$i]
  if ($t -lt 0) { $dB[$i] = 0.8; continue }
  $over = $yRef - $t
  if ($over -gt 0) {
    $v = ($over / 15.0) * 0.6
    if ($v -gt 2.5) { $v = 2.5 }
    $dB[$i] = $v
  } else { $dB[$i] = 0.0 }
}
# 平滑（窗口 ±4 格）
$sm = New-Object double[] $n
for ($i = 0; $i -lt $n; $i++) {
  $a = [math]::Max(0, $i - 4); $b = [math]::Min($n - 1, $i + 4); $s = 0.0; $c = 0
  for ($j = $a; $j -le $b; $j++) { $s += $dB[$j]; $c++ }
  $sm[$i] = $s / $c
}
$sm[0] = 0.0; $sm[$n - 1] = 0.0

# 每 6 格取一个路径点
$pts = New-Object System.Collections.ArrayList
for ($i = 0; $i -lt $n; $i += 6) {
  $y = [int][math]::Round($yZero + $sm[$i] * 15.0)
  [void]$pts.Add([pscustomobject]@{ x = $xs[$i]; y = $y })
}
$lastX = $xs[$n - 1]; $lastY = [int][math]::Round($yZero + $sm[$n - 1] * 15.0)
[void]$pts.Add([pscustomobject]@{ x = $lastX; y = $lastY })

$json = ConvertTo-Json -InputObject @($pts) -Depth 3 -Compress
Set-Content -LiteralPath $outJson -Value $json -Encoding UTF8

Write-Output ("yRef=" + $yRef + " validCols=" + $valid.Count + " pts=" + $pts.Count)
$show = @()
for ($i = 0; $i -lt $n; $i += 25) { $show += ("x=" + $xs[$i] + " dB=" + [math]::Round($sm[$i], 2)) }
Write-Output ($show -join ' | ')