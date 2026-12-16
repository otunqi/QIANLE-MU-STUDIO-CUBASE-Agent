param(
    [string]$Channel = "Audio 01",
    [string]$Insert  = "Pro-Q 4",
    [string]$Plan    = ""   # JSON 文件路径，默认用内置 4 段方案
)

$ErrorActionPreference = "Stop"
$py = 'C:\Users\Administrator\Doubao\cubase-ai\cubase-ai-bridge\.venv\Scripts\python.exe'
$cb = 'C:\Users\Administrator\Doubao\cubase-ai\tools\call_bridge.py'

if ([string]::IsNullOrWhiteSpace($Plan)) {
    $planJson = @'
[
 {"param":"Band 2 Used","value":1},
 {"param":"Band 2 Shape","display":"Bell"},
 {"param":"Band 2 Frequency","display":250},
 {"param":"Band 2 Q","display":2.5},
 {"param":"Band 2 Gain","display":-3},

 {"param":"Band 3 Used","value":1},
 {"param":"Band 3 Shape","display":"Bell"},
 {"param":"Band 3 Frequency","display":450},
 {"param":"Band 3 Q","display":1.2},
 {"param":"Band 3 Gain","display":2},

 {"param":"Band 4 Used","value":1},
 {"param":"Band 4 Shape","display":"High Shelf"},
 {"param":"Band 4 Frequency","display":8000},
 {"param":"Band 4 Gain","display":1.5}
]
'@
} else {
    $planJson = Get-Content -LiteralPath $Plan -Raw -Encoding UTF8
}

$steps = $planJson | ConvertFrom-Json
$ok = 0; $fail = 0

foreach ($s in $steps) {
    $req = [ordered]@{ channel = $Channel; insert = $Insert; param = $s.param }
    if ($null -ne $s.value)   { $req.value   = $s.value }
    if ($null -ne $s.display) { $req.display = $s.display }
    $body = $req | ConvertTo-Json -Compress

    try {
        $raw = & $py $cb cubase_set_plugin_param $body 2>&1 | Out-String
        $obj = $raw | ConvertFrom-Json
        if ($obj.ok) {
            "OK   {0,-22} -> {1}" -f $s.param, $obj.observed.after
            $ok++
        } else {
            "FAIL {0,-22} : {1}" -f $s.param, $obj.error
            $fail++
        }
    } catch {
        "ERR  {0,-22} : {1}" -f $s.param, $_.Exception.Message
        $fail++
    }
}

""
"=== 完成：成功 $ok / 失败 $fail ==="