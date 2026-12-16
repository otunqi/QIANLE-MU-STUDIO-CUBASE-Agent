Add-Type 'using System;using System.Runtime.InteropServices;public class RC{[DllImport("user32.dll")]public static extern bool SetCursorPos(int X,int Y);[DllImport("user32.dll")]public static extern void mouse_event(uint f,uint dx,uint dy,uint d,int e);[DllImport("user32.dll")]public static extern IntPtr FindWindow(string c,string n);[DllImport("user32.dll")]public static extern bool GetWindowRect(IntPtr h,ref RECT r);public struct RECT{public int L;public int T;public int R;public int B;}}'
$h = [RC]::FindWindow('Cubase Pro','Cubase Pro 工程，作者 otun - AI混')
if ($h -eq [IntPtr]::Zero) { $h = [RC]::FindWindow($null,'Cubase Pro 工程，作者 otun - AI混') }
$r = New-Object RC+RECT
[RC]::GetWindowRect($h, [ref]$r) | Out-Null
$ox = $r.L; $oy = $r.T
$x = [int]$args[0] + $ox
$y = [int]$args[1] + $oy
[RC]::SetCursorPos($x, $y) | Out-Null
Start-Sleep -Milliseconds 120
[RC]::mouse_event(0x0008, 0, 0, 0, 0)
Start-Sleep -Milliseconds 60
[RC]::mouse_event(0x0010, 0, 0, 0, 0)
Write-Output "RCLICK $($args[0]),$($args[1]) origin=$ox,$oy"