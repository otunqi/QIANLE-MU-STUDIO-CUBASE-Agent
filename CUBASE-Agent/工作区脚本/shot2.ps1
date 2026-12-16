. "$PSScriptRoot\guilib.ps1"
$proc = Get-CubaseWin
if (-not $proc) { Write-Output 'NO_CUBASE_WINDOW'; exit 1 }
$h = $proc.MainWindowHandle
[void][G]::ShowWindow($h, 9)
[void][G]::SetForegroundWindow($h)
Start-Sleep -Milliseconds 350
$r = New-Object G+RECT
[void][G]::GetWindowRect($h, [ref]$r)
$w = $r.Right - $r.Left
$ht = $r.Bottom - $r.Top
Write-Output ("RECT=" + $r.Left + "," + $r.Top + "," + $w + "," + $ht)
$sb = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
Write-Output ("SCREEN=" + $sb.Width + "x" + $sb.Height)
$out = $args[0]
$bmp = New-Object System.Drawing.Bitmap($w, $ht)
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($r.Left, $r.Top, 0, 0, (New-Object System.Drawing.Size($w, $ht)))
$bmp.Save($out, [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()
Write-Output ("SAVED=" + $out + " " + $w + "x" + $ht)