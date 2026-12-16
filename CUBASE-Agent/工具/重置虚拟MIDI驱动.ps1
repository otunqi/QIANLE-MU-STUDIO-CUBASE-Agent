$ErrorActionPreference = 'Continue'
$log = 'C:\Users\Administrator\Desktop\Agent\CUBASE-Agent\工具\reset_midi.log'
"=== $(Get-Date -Format 'HH:mm:ss') 开始 ===" | Out-File $log -Encoding UTF8

try {
    Restart-Service -Name teVirtualMIDI64 -Force -ErrorAction Stop
    "teVirtualMIDI64 驱动已重启" | Out-File $log -Append -Encoding UTF8
} catch {
    "teVirtualMIDI64 重启失败: $($_.Exception.Message)" | Out-File $log -Append -Encoding UTF8
}

Start-Sleep -Seconds 3

Get-PnpDevice -ErrorAction SilentlyContinue |
    Where-Object { $_.FriendlyName -match 'teVirtualMIDI' } |
    Select-Object Status, FriendlyName, InstanceId |
    Format-Table -AutoSize |
    Out-String |
    Out-File $log -Append -Encoding UTF8

"=== 完成 ===" | Out-File $log -Append -Encoding UTF8
