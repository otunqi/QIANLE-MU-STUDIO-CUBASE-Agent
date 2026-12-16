# 按用户授权清理 MIDI 端口节点
# 授权范围：TouchOSC 整套 + 第一档(重复残留) + 第二档(Waves SoundGrid)
# 严禁触碰：AIBRIDGE_* / teVirtualMIDI(桥接)、SMK25 现用实例、X8、Windows 内置 MIDI2.0
$ErrorActionPreference = "Continue"
Start-Transcript -Path "$env:TEMP\cleanmidi2.log" -Force | Out-Null

# 顺序：先子后父
$groups = [ordered]@{
  "TouchOSC-在用端点" = @(
    "SWD\MMDEVAPI\MIDIU_KSA_14844649857380803529_0_0",
    "SWD\MMDEVAPI\MIDIU_KSA_14844649857380803529_1_0",
    "SWD\MIDISRV\MIDIU_KSA_14844649857380803529"
  )
  "TouchOSC-旧残留" = @(
    "SWD\MMDEVAPI\MIDIU_KSA_16285050341202283113_0_0",
    "SWD\MMDEVAPI\MIDIU_KSA_16285050341202283113_1_0",
    "SWD\MIDISRV\MIDIU_KSA_16285050341202283113",
    "SWD\MMDEVAPI\MIDII_78289FD4.P_0000",
    "SWD\MMDEVAPI\MIDII_96317EFF.P_0001"
  )
  "第一档-SMK25旧实例" = @(
    "SWD\MMDEVAPI\MIDIU_KSA_10929727582506692772_0_0",
    "SWD\MMDEVAPI\MIDIU_KSA_10929727582506692772_0_1",
    "SWD\MMDEVAPI\MIDIU_KSA_10929727582506692772_0_2",
    "SWD\MMDEVAPI\MIDIU_KSA_10929727582506692772_1_0",
    "SWD\MMDEVAPI\MIDIU_KSA_10929727582506692772_1_1",
    "SWD\MMDEVAPI\MIDIU_KSA_10929727582506692772_1_2",
    "SWD\MIDISRV\MIDIU_KSA_10929727582506692772"
  )
  "第二档-Waves SoundGrid" = @(
    "SWD\MMDEVAPI\MIDIU_KSA_2237713434172167271_0_0",
    "SWD\MMDEVAPI\MIDIU_KSA_2237713434172167271_0_1",
    "SWD\MMDEVAPI\MIDIU_KSA_2237713434172167271_1_0",
    "SWD\MMDEVAPI\MIDIU_KSA_2237713434172167271_1_1",
    "SWD\MIDISRV\MIDIU_KSA_2237713434172167271"
  )
  "TouchOSC-Bome总线" = @(
    "BOMEBUS\BOMEMIDI\01",
    "ROOT\SYSTEM\0002"
  )
}

# 硬保护：出现这些关键字一律跳过
$guard = @("2231017408357686856", "10740735200099387044", "2248540476043655770")

$ok = 0; $fail = 0; $skip = 0
foreach ($g in $groups.Keys) {
    Write-Host "`n───── $g ─────"
    foreach ($t in $groups[$g]) {
        $blocked = $false
        foreach ($gd in $guard) { if ($t -match $gd) { $blocked = $true } }
        if ($blocked) { $skip++; Write-Host "!! 保护跳过 $t"; continue }

        $dev = Get-PnpDevice -InstanceId $t -ErrorAction SilentlyContinue
        if (-not $dev) { $skip++; Write-Host "跳过(不存在) $t"; continue }

        $out = & pnputil /remove-device "$t" 2>&1 | Out-String
        if ($LASTEXITCODE -eq 0) { $ok++; Write-Host ("OK   [" + $dev.FriendlyName + "] " + $t) }
        else {
            $fail++
            $msg = ($out.Trim() -split "`n" | Select-Object -Last 1)
            Write-Host ("FAIL [" + $dev.FriendlyName + "] " + $t + " => " + $msg)
        }
    }
}

Write-Host "`n═════ 结果：成功 $ok / 失败 $fail / 跳过 $skip ═════"
Write-Host "`n=== 剩余 MIDI 设备 ==="
Get-PnpDevice -ErrorAction SilentlyContinue | Where-Object { $_.InstanceId -match "MIDIU|MIDII_|BOMEMIDI" } |
  Select-Object Status, FriendlyName, InstanceId | Sort-Object InstanceId | Format-Table -AutoSize -Wrap
Stop-Transcript | Out-Null
