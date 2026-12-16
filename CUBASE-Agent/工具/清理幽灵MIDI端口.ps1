# 清理 loopMIDI(teVirtualMIDI) 驱动下已失效的 MIDI 端点节点
# 只删 Status=Unknown 的幽灵端口，保留 AIBRIDGE_TO_CUBASE / AIBRIDGE_FROM_CUBASE 实际在用的端点
$ErrorActionPreference = "Continue"
Start-Transcript -Path "$env:TEMP\cleanmidi_admin.log" -Force | Out-Null

$targets = @(
    "SWD\MMDEVAPI\MIDIU_KSA_2231017408357686856_0_2",
    "SWD\MMDEVAPI\MIDIU_KSA_2231017408357686856_0_3",
    "SWD\MMDEVAPI\MIDIU_KSA_2231017408357686856_0_4",
    "SWD\MMDEVAPI\MIDIU_KSA_2231017408357686856_0_5",
    "SWD\MMDEVAPI\MIDIU_KSA_2231017408357686856_0_6",
    "SWD\MMDEVAPI\MIDIU_KSA_2231017408357686856_0_7",
    "SWD\MMDEVAPI\MIDIU_KSA_2231017408357686856_0_8",
    "SWD\MMDEVAPI\MIDIU_KSA_2231017408357686856_1_2",
    "SWD\MMDEVAPI\MIDIU_KSA_2231017408357686856_1_3",
    "SWD\MMDEVAPI\MIDIU_KSA_2231017408357686856_1_4",
    "SWD\MMDEVAPI\MIDIU_KSA_2231017408357686856_1_5",
    "SWD\MMDEVAPI\MIDIU_KSA_2231017408357686856_1_6",
    "SWD\MMDEVAPI\MIDIU_KSA_2231017408357686856_1_7",
    "SWD\MMDEVAPI\MIDIU_KSA_2231017408357686856_1_8",
    "SWD\MMDEVAPI\MIDIU_KSA_2231017408357686856_002_0_0",
    "SWD\MMDEVAPI\MIDIU_KSA_2231017408357686856_002_0_1",
    "SWD\MMDEVAPI\MIDIU_KSA_2231017408357686856_002_1_0",
    "SWD\MMDEVAPI\MIDIU_KSA_2231017408357686856_002_1_1"
)

$ok = 0; $fail = 0
foreach ($t in $targets) {
    $dev = Get-PnpDevice -InstanceId $t -ErrorAction SilentlyContinue
    if (-not $dev) { Write-Host "跳过(不存在) $t"; continue }
    if ($dev.Status -eq "OK") { Write-Host "跳过(在用)   $t"; continue }
    $out = & pnputil /remove-device "$t" 2>&1 | Out-String
    if ($LASTEXITCODE -eq 0) { $ok++; Write-Host ("删除成功 [" + $dev.FriendlyName + "] " + $t) }
    else { $fail++; Write-Host ("删除失败 [" + $dev.FriendlyName + "] " + $t + " => " + ($out.Trim() -split "`n" | Select-Object -Last 1)) }
}

# 最后清掉重复的驱动实例节点
$dup = "SWD\MIDISRV\MIDIU_KSA_2231017408357686856_002"
$d = Get-PnpDevice -InstanceId $dup -ErrorAction SilentlyContinue
if ($d -and $d.Status -ne "OK") {
    $out = & pnputil /remove-device "$dup" 2>&1 | Out-String
    if ($LASTEXITCODE -eq 0) { $ok++; Write-Host "删除成功 [重复驱动实例] $dup" }
    else { $fail++; Write-Host ("删除失败 [重复驱动实例] " + ($out.Trim() -split "`n" | Select-Object -Last 1)) }
}

Write-Host ""
Write-Host ("完成：成功 $ok 项，失败 $fail 项")
Write-Host "剩余 loopMIDI 端点："
Get-PnpDevice -ErrorAction SilentlyContinue | Where-Object { $_.InstanceId -like "SWD\MMDEVAPI\MIDIU_KSA_2231017408357686856*" -or $_.InstanceId -like "SWD\MIDISRV\MIDIU_KSA_2231017408357686856*" } | Select-Object Status,FriendlyName,InstanceId | Format-Table -AutoSize
Stop-Transcript | Out-Null
