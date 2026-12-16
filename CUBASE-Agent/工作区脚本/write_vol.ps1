$ws = 'C:\Users\Administrator\AppData\Local\Doubao\User Data\Profile 1\.doubao\agent_mode\workspace\.sessions\38460536628094722\agents\m_0cwriv2EVRf'
$py = 'C:\Users\Administrator\Doubao\cubase-ai\cubase-ai-bridge\.venv\Scripts\python.exe'
$log = "$ws\write_vol.log"
"=== 开始 $(Get-Date -Format HH:mm:ss) ===" | Out-File $log -Encoding UTF8

# 1. 先停走带
'{"action":"stop"}' | Set-Content "$ws\wv_stop.json" -Encoding UTF8
& $py "$ws\cb.py" cubase_set_transport "$ws\wv_stop.json" 2>&1 | Out-Null
Start-Sleep -Seconds 1

# 2. 三段依次写入（边播边写）
$ranges = @(
    @{file='wv1.json'; from=43; to=56; pts=@(@(43.5,0),@(44.6,-1.5),@(54.4,-1.5),@(55.5,0))},
    @{file='wv2.json'; from=75; to=84; pts=@(@(75.5,0),@(76.6,-0.5),@(82.4,-0.5),@(83.5,0))},
    @{file='wv3.json'; from=91; to=100; pts=@(@(91.5,0),@(92.6,-1.3),@(98.4,-1.3),@(99.5,0))}
)
foreach ($r in $ranges) {
    $body = @{track='Audio 01'; from_bar=$r.from; to_bar=$r.to; quiet=$false; parameter='volume'; points=$r.pts} | ConvertTo-Json -Depth 6 -Compress
    $body | Set-Content "$ws\$($r.file)" -Encoding UTF8
    $out = & $py "$ws\cb.py" cubase_write_automation "$ws\$($r.file)" 2>&1 | Out-String
    "段 $($r.from)-$($r.to): $($out -replace '\s+',' ')".Substring(0, [Math]::Min(200, ("段 $($r.from)-$($r.to): $($out -replace '\s+',' ')".Length))) | Out-File $log -Append -Encoding UTF8
}
"=== 结束 $(Get-Date -Format HH:mm:ss) ===" | Out-File $log -Append -Encoding UTF8