$env:CUBASE_AI_PROJECTS = 'C:\Users\Administrator\Desktop'
$py = 'C:\Users\Administrator\Doubao\cubase-ai\cubase-ai-bridge\.venv\Scripts\python.exe'
$cb = 'C:\Users\Administrator\Doubao\cubase-ai\tools\call_bridge.py'
$p = Join-Path $PSScriptRoot 'payload.json'
$json = Get-Content -Raw -LiteralPath $p
& $py $cb $args[0] $json