# 搭 BitForge PM 试音环境：三条轨 x 三种鼓音色，各写 3 个音符，导出分轨
$ErrorActionPreference = "Continue"
$CLI = "C:\Users\Administrator\Desktop\Agent\CUBASE-Agent\cubase.cmd"
$LOG = "$env:TEMP\bf_setup.log"
"=== 开始 $(Get-Date -Format 'HH:mm:ss') ===" | Out-File $LOG -Encoding utf8

function Run-Cli($args1) {
    $out = & cmd /c "`"$CLI`" $args1" 2>&1 | Out-String
    return $out
}

$tracks = @(
    @{ name = "T KICK";  prog = "KICK DRUM" },
    @{ name = "T SNARE"; prog = "SNARE" },
    @{ name = "T HAT";   prog = "HAT" }
)

foreach ($t in $tracks) {
    "--- 建轨 $($t.name) ---" | Out-File $LOG -Append -Encoding utf8
    $r = Run-Cli "tool cubase_add_track type=instrument name=`"$($t.name)`""
    $r | Out-File $LOG -Append -Encoding utf8
    if ($r -match "✗") { "!! 建轨失败" | Out-File $LOG -Append -Encoding utf8 }
}

foreach ($t in $tracks) {
    "--- 设音色 $($t.name) -> $($t.prog) ---" | Out-File $LOG -Append -Encoding utf8
    $r = Run-Cli "tool cubase_set_plugin_param channel=`"$($t.name)`" insert=instrument param=1 display=`"$($t.prog)`""
    ($r -split "`n" | Select-Object -First 14) -join "`n" | Out-File $LOG -Append -Encoding utf8
}

foreach ($t in $tracks) {
    "--- 写音符 $($t.name) ---" | Out-File $LOG -Append -Encoding utf8
    $notes = '[[60,0,0.25,110],[60,4,0.25,110],[60,8,0.25,110]]'
    $r = Run-Cli "tool cubase_write_midi track=`"$($t.name)`" bar=60 notes=`"$notes`""
    ($r -split "`n" | Select-Object -First 12) -join "`n" | Out-File $LOG -Append -Encoding utf8
}

"--- 导出分轨 ---" | Out-File $LOG -Append -Encoding utf8
$folder = "C:\Users\Administrator\Desktop\Agent\CUBASE-Agent\参考样例\BF测试"
$r = Run-Cli "tool cubase_export_stems tracks=`"T KICK`" tracks=`"T SNARE`" tracks=`"T HAT`" start=60 end=63 folder=`"$folder`" analyze=false"
($r -split "`n" | Select-Object -First 30) -join "`n" | Out-File $LOG -Append -Encoding utf8
"=== 结束 $(Get-Date -Format 'HH:mm:ss') ===" | Out-File $LOG -Append -Encoding utf8