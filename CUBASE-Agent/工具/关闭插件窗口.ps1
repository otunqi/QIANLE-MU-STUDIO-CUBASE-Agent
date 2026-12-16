# 关闭 Cubase 的插件编辑器窗口（标题形如 "24 - BitForge PM"）
# 这些窗口打开时 bridge 会报 "Cubase is still busy"
param([switch]$Quiet)

$sig = @'
using System;
using System.Text;
using System.Collections.Generic;
using System.Runtime.InteropServices;

public class WinUtil {
    public delegate bool EnumWindowsProc(IntPtr hWnd, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool EnumWindows(EnumWindowsProc cb, IntPtr p);
    [DllImport("user32.dll")] public static extern int GetWindowTextLength(IntPtr h);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint msg, IntPtr w, IntPtr l);

    public static List<string[]> List(uint targetPid) {
        var res = new List<string[]>();
        EnumWindows((h, p) => {
            uint pid; GetWindowThreadProcessId(h, out pid);
            if (pid != targetPid) return true;
            if (!IsWindowVisible(h)) return true;
            int len = GetWindowTextLength(h);
            if (len == 0) return true;
            var sb = new StringBuilder(len + 2);
            GetWindowText(h, sb, sb.Capacity);
            res.Add(new string[]{ h.ToString(), sb.ToString() });
            return true;
        }, IntPtr.Zero);
        return res;
    }
    public static void Close(IntPtr h) { PostMessage(h, 0x0010, IntPtr.Zero, IntPtr.Zero); }
}
'@
if (-not ("WinUtil" -as [type])) { Add-Type -TypeDefinition $sig -Language CSharp }

$proc = Get-Process Cubase* -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $proc) { Write-Host "Cubase 没在运行"; exit 1 }

$wins = [WinUtil]::List([uint32]$proc.Id)
$pat = '^\d+\s*-\s*\S'
$closed = 0
foreach ($w in $wins) {
    $h = [IntPtr][int64]$w[0]
    $t = $w[1]
    if ($t -match $pat) {
        if (-not $Quiet) { Write-Host "关闭: $t" }
        [WinUtil]::Close($h)
        $closed++
    }
}
if (-not $Quiet) {
    Write-Host "共关闭 $closed 个插件窗口"
    Write-Host "`n当前 Cubase 顶层窗口："
    foreach ($w in [WinUtil]::List([uint32]$proc.Id)) { Write-Host ("  " + $w[1]) }
}