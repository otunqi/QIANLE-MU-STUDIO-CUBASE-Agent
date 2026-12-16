# NOSI-DUR 复刻：T KICK=底鼓(KICK DRUM)，BF TEST=军鼓(SNARE)，写回原节奏位置
$ErrorActionPreference = "Continue"
$CLI = "C:\Users\Administrator\Desktop\Agent\CUBASE-Agent\cubase.cmd"
$CLOSER = "C:\Users\Administrator\Desktop\Agent\CUBASE-Agent\工具\关闭插件窗口.ps1"
$LOG = "$env:TEMP\replica.log"
"=== 开始 $(Get-Date -Format 'HH:mm:ss') ===" | Out-File $LOG -Encoding utf8
function Log($s) { $s | Out-File $LOG -Append -Encoding utf8 }
function Run($a) { (& cmd /c "`"$CLI`" $a" 2>&1 | Out-String) }
function CW { & pwsh -NoProfile -File $CLOSER -Quiet | Out-Null }
function Step($title, $a) {
    Log "`n--- $title ---"
    CW
    $r = Run $a
    Log (($r -split "`n" | Select-Object -First 12) -join "`n")
    CW
}

# 0) 快照保险
Step "快照" 'ckpt save nosi-replica-before'

# 1) 静音测试残留事件（bar 60）
Step "静音 BF TEST 测试音符" 'tool cubase_edit_event track="BF TEST" at=60 action=mute'
Step "静音渲染轨测试音频" 'tool cubase_edit_event track="无标题 (R)" at=60 action=mute'

# 2) BF TEST 切军鼓音色
Step "BF TEST -> SNARE" 'tool cubase_set_plugin_param channel="BF TEST" insert=instrument param=1 display="SNARE"'

# 3) 底鼓节奏（bar 8 起：8/9/10 小节 1 拍 + 3 拍后半，11 小节 1 拍）
$kick = '[[60,0,0.25,100],[60,2.5,0.25,100],[60,4,0.25,100],[60,6.5,0.25,100],[60,8,0.25,100],[60,10.5,0.25,100],[60,12,0.25,100]]'
Step "写底鼓 bar8" "tool cubase_write_midi track=`"T KICK`" bar=8 notes=`"$kick`""

# 4) 军鼓节奏（bar 8-18 的 2/4 拍，含缺拍；bar 46-52 每小节 2/4 拍）
$sn = '[[60,1,0.25,118],[60,3,0.25,118],[60,5,0.25,118],[60,9,0.25,118],[60,11,0.25,118],[60,13,0.25,118],[60,17,0.25,118],[60,19,0.25,118],[60,21,0.25,118],[60,23,0.25,118],[60,25,0.25,118],[60,27,0.25,118],[60,29,0.25,118],[60,31,0.25,118],[60,33,0.25,118],[60,35,0.25,118],[60,37,0.25,118],[60,41,0.25,118],[60,43,0.25,118],[60,153,0.25,118],[60,155,0.25,118],[60,157,0.25,118],[60,159,0.25,118],[60,161,0.25,118],[60,163,0.25,118],[60,165,0.25,118],[60,167,0.25,118],[60,169,0.25,118],[60,171,0.25,118],[60,173,0.25,118],[60,175,0.25,118],[60,177,0.25,118],[60,179,0.25,118]]'
Step "写军鼓 bar8+46" "tool cubase_write_midi track=`"BF TEST`" bar=8 notes=`"$sn`""

# 5) 改名 + 电平对齐原轨(-19dB) + 静音原 NOSI-DUR
Step "改名底鼓轨" 'tool cubase_rename_track channel="T KICK" name="NOSI-KICK复刻"'
Step "改名军鼓轨" 'tool cubase_rename_track channel="BF TEST" name="NOSI-SNARE复刻"'
Step "底鼓电平" 'tool cubase_set_channel channel="NOSI-KICK复刻" volume_db=-19 pan=0'
Step "军鼓电平" 'tool cubase_set_channel channel="NOSI-SNARE复刻" volume_db=-19 pan=0'
Step "静音原 NOSI-DUR" 'tool cubase_set_channel channel="NOSI-DUR" mute=true'

"`n=== 结束 $(Get-Date -Format 'HH:mm:ss') ===" | Out-File $LOG -Append -Encoding utf8