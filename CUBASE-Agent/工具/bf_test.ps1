# BitForge PM 鼓音色试音：同一条轨上依次切音色、写音符、导出单轨
$ErrorActionPreference = "Continue"
$CLI = "C:\Users\Administrator\Desktop\Agent\CUBASE-Agent\cubase.cmd"
$CLOSER = "C:\Users\Administrator\Desktop\Agent\CUBASE-Agent\工具\关闭插件窗口.ps1"
$LOG = "$env:TEMP\bf_test.log"
"=== 开始 $(Get-Date -Format 'HH:mm:ss') ===" | Out-File $LOG -Encoding utf8

function Log($s) { $s | Out-File $LOG -Append -Encoding utf8 }
function Run($a) { (& cmd /c "`"$CLI`" $a" 2>&1 | Out-String) }
function CloseWins { & pwsh -NoProfile -File $CLOSER -Quiet | Out-Null }

$TRACK = "T KICK"
$BASE = "C:\Users\Administrator\Desktop\Agent\CUBASE-Agent\参考样例\BF测试"

$cases = @(
    @{ prog = "KICK DRUM"; bar = 60 },
    @{ prog = "SNARE";     bar = 62 },
    @{ prog = "HAT";       bar = 64 },
    @{ prog = "TIMPANI";   bar = 66 }
)

foreach ($c in $cases) {
    Log "`n--- $($c.prog) @ bar $($c.bar) ---"
    CloseWins

    $r = Run "tool cubase_set_plugin_param channel=`"$TRACK`" insert=instrument param=1 display=`"$($c.prog)`""
    Log (($r -split "`n" | Select-Object -First 10) -join "`n")
    CloseWins

    $notes = '[[60,0,0.25,110],[60,4,0.25,110],[60,8,0.25,110]]'
    $r = Run "tool cubase_write_midi track=`"$TRACK`" bar=$($c.bar) notes=`"$notes`""
    Log (($r -split "`n" | Select-Object -First 10) -join "`n")
    CloseWins

    $safe = ($c.prog -replace " ", "_")
    $folder = Join-Path $BASE $safe
    $r = Run "tool cubase_export_stems tracks=`"$TRACK`" start=$($c.bar) end=$($c.bar + 1) folder=`"$folder`" analyze=false"
    Log (($r -split "`n" | Select-Object -First 16) -join "`n")
    CloseWins
    Log "  导出到 $folder"
}

"`n=== 结束 $(Get-Date -Format 'HH:mm:ss') ===" | Out-File $LOG -Append -Encoding utf8