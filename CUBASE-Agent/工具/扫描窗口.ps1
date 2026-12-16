# 全量扫描：找出标题含 " - " 的窗口（含子窗口），显示进程、类名、可见性
$sig = @'
using System;
using System.Text;
using System.Collections.Generic;
using System.Runtime.InteropServices;

public class Win2 {
    public delegate bool EnumProc(IntPtr h, IntPtr p);
    [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc cb, IntPtr p);
    [DllImport("user32.dll")] public static extern bool EnumChildWindows(IntPtr parent, EnumProc cb, IntPtr p);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetClassName(IntPtr h, StringBuilder s, int n);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll")] public static extern bool IsWindowEnabled(IntPtr h);
    [DllImport("user32.dll")] public static extern IntPtr GetParent(IntPtr h);
    [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);

    public static List<string[]> All() {
        var res = new List<string[]>();
        EnumWindows((h, p) => {
            uint pid; GetWindowThreadProcessId(h, out pid);
            var t = new StringBuilder(512); GetWindowText(h, t, 512);
            var c = new StringBuilder(256); GetClassName(h, c, 256);
            res.Add(new string[]{ h.ToString(), pid.ToString(), c.ToString(),
                                  IsWindowVisible(h) ? "1" : "0",
                                  IsWindowEnabled(h) ? "1" : "0",
                                  GetParent(h).ToString(), t.ToString() });
            return true;
        }, IntPtr.Zero);
        return res;
    }
}
'@
if (-not ("Win2" -as [type])) { Add-Type -TypeDefinition $sig -Language CSharp }

$procs = @{}
Get-Process | ForEach-Object { $procs[[uint32]$_.Id] = $_.ProcessName }

$all = [Win2]::All()
Write-Host "=== 标题匹配 '数字 - 名称' 的窗口 ==="
foreach ($w in $all) {
    if ($w[6] -match '^\d+\s*-\s*\S') {
        $pname = $procs[[uint32]$w[1]]
        Write-Host ("hwnd={0,-10} pid={1,-7} {2,-14} 可见={3} 可用={4} 父={5} 类={6} 标题='{7}'" -f $w[0], $w[1], $pname, $w[3], $w[4], $w[5], $w[2], $w[6])
    }
}

Write-Host "`n=== Cubase 进程的所有顶层窗口 ==="
$cub = Get-Process Cubase* -ErrorAction SilentlyContinue
foreach ($c in $cub) {
    foreach ($w in $all) {
        if ([uint32]$w[1] -eq [uint32]$c.Id) {
            Write-Host ("hwnd={0,-10} 可见={1} 可用={2} 类={3} 标题='{4}'" -f $w[0], $w[3], $w[4], $w[2], $w[6])
        }
    }
}