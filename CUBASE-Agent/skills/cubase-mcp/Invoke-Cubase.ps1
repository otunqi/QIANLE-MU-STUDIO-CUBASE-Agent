param(
 [Parameter(Mandatory=$true)][string]$Tool,
 [hashtable]$Arguments=@{},
 [switch]$Candidate
)
$ErrorActionPreference='Stop'
if ($Tool -notlike 'cubase_*') {$Tool='cubase_'+$Tool}
$request=@{jsonrpc='2.0';id=1;method='tools/call';params=@{name=$Tool;arguments=$Arguments}}
$OutputEncoding=[Text.UTF8Encoding]::new($false)
$program=if($Candidate){"$PSScriptRoot\Candidate.exe"}else{"$PSScriptRoot\CubaseMCP.exe"}
$reply=$request | ConvertTo-Json -Depth 12 -Compress | & $program | ConvertFrom-Json
if ($LASTEXITCODE -or !$reply.result) { throw "MCP failed: $($reply.error.message)" }
if ($reply.result.isError) {throw $reply.result.content[0].text}
$reply.result.content[0].text | ConvertFrom-Json
