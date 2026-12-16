param([int]$b1, [int]$b2, [double]$cap)
$ws = Split-Path -Parent $MyInvocation.MyCommand.Path
$py = 'C:\Users\Administrator\Doubao\cubase-ai\cubase-ai-bridge\.venv\Scripts\python.exe'
$wav = 'C:\Users\Administrator\Desktop\红尘问道\红尘问道修音干声.wav'

$t0 = ($b1 - 1) * 2.0
$t1 = ($b2 - 1) * 2.0

('{"action":"cycle_on","cycle_left":"' + $b1 + '.1.1.0","cycle_right":"' + $b2 + '.1.1.0"}') | Set-Content -LiteralPath "$ws\pc.json" -Encoding UTF8
& $py "$ws\cb.py" cubase_set_transport "$ws\pc.json" 2>&1 | Out-Null
'{"command":"Zoom/Zoom to Locators"}' | Set-Content -LiteralPath "$ws\pz.json" -Encoding UTF8
& $py "$ws\cb.py" cubase_run_command "$ws\pz.json" 2>&1 | Out-Null
Start-Sleep -Milliseconds 800

$shot = "$ws\seg.png"
& "$ws\shot2.ps1" $shot | Out-Null

Add-Type -AssemblyName System.Drawing
$b = New-Object System.Drawing.Bitmap($shot)
$xs = @()
for ($x = 600; $x -lt 2050; $x += 2) {
  $c = $b.GetPixel($x, 195)
  if ($c.B -gt 90 -and $c.B -gt ($c.R + 30) -and $c.B -gt ($c.G + 15)) { $xs += $x }
}
$b.Dispose()
$x0 = 772.0; $x1 = 1902.0
if ($xs.Count -gt 10) { $x0 = [double]$xs[0]; $x1 = [double]$xs[-1] }

$path = "$ws\seg_$($b1)_$($b2).json"
& $py "$ws\pack\env_gen.py" --wav $wav --t0 $t0 --t1 $t1 --x0 $x0 --x1 $x1 --y0 460 --pxdb 25 --cap $cap --out $path 2>&1 | Out-String | Write-Output

& "$ws\pathdrag2.ps1" $path "$ws\draw_$($b1).png" 1 | Out-Null
Start-Sleep -Milliseconds 400
Write-Output ("SEG $b1-$b2 cap=$cap x=$x0..$x1 done")