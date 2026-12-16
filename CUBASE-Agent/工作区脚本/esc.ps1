Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$sig = @'
using System;
using System.Runtime.InteropServices;
public class K {
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern IntPtr FindWindow(string cls, string title);
  [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint msg, IntPtr w, IntPtr l);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc cb, IntPtr p);
  public delegate bool EnumProc(IntPtr h, IntPtr p);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetWindowTextW(IntPtr h, System.Text.StringBuilder s, int n);
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
}
'@
if (-not ('K' -as [type])) { Add-Type -TypeDefinition $sig }

function Close-CubaseDialogs {
  $procIds = @(Get-Process | Where-Object { $_.ProcessName -like 'Cubase*' } | ForEach-Object { $_.Id })
  if ($procIds.Count -eq 0) { Write-Output 'NO_CUBASE_PROC'; return }
  $found = New-Object System.Collections.ArrayList
  $cb = [K+EnumProc]{
    param($h, $p)
    if ([K]::IsWindowVisible($h)) {
      $sb = New-Object System.Text.StringBuilder 512
      [void][K]::GetWindowTextW($h, $sb, 512)
      $t = $sb.ToString()
      $pid = 0
      [void][K]::GetWindowThreadProcessId($h, [ref]$pid)
      if ($pid -and $script:procIds -contains $pid -and $t.Length -gt 0) {
        [void]$script:found.Add([pscustomobject]@{ h = $h; t = $t })
      }
    }
    return $true
  }
  $script:procIds = $procIds
  $script:found = $found
  [void][K]::EnumWindows($cb, [IntPtr]::Zero)
  foreach ($w in $script:found) {
    Write-Output ("WIN: " + $w.t)
  }
  return $script:found
}

$target = if ($args.Count -gt 0) { $args[0] } else { '' }
$wins = Close-CubaseDialogs
if ($target) {
  foreach ($w in $wins) {
    if ($w.t -like "*$target*") {
      [void][K]::SetForegroundWindow($w.h)
      Start-Sleep -Milliseconds 150
      [void][K]::PostMessage($w.h, 0x0100, [IntPtr]0x1B, [IntPtr]::Zero)
      [void][K]::PostMessage($w.h, 0x0101, [IntPtr]0x1B, [IntPtr]::Zero)
      Start-Sleep -Milliseconds 200
      [void][K]::PostMessage($w.h, 0x0010, [IntPtr]::Zero, [IntPtr]::Zero)
      Write-Output ("ESC_SENT: " + $w.t)
    }
  }
}