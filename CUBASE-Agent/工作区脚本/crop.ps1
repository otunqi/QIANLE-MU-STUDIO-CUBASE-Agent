Add-Type -AssemblyName System.Drawing
$in = $args[0]; $out = $args[1]
$x = [int]$args[2]; $y = [int]$args[3]; $w = [int]$args[4]; $h = [int]$args[5]
$scale = if ($args.Count -gt 6) { [double]$args[6] } else { 2.0 }
$src = [System.Drawing.Image]::FromFile($in)
$dw = [int]($w * $scale); $dh = [int]($h * $scale)
$bmp = New-Object System.Drawing.Bitmap($dw, $dh)
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::NearestNeighbor
$g.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::Half
$srcRect = New-Object System.Drawing.Rectangle($x, $y, $w, $h)
$dstRect = New-Object System.Drawing.Rectangle(0, 0, $dw, $dh)
$g.DrawImage($src, $dstRect, $srcRect, [System.Drawing.GraphicsUnit]::Pixel)
$bmp.Save($out, [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose(); $src.Dispose()
Write-Output ("CROPPED=" + $out)