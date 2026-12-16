[CmdletBinding()]
param(
    [string[]] $Schema,
    [string] $McpRoot = $env:CUBASE_MCP_ROOT
)
$ErrorActionPreference = 'Stop'
if ([string]::IsNullOrWhiteSpace($McpRoot)) {
    $localConfig = Join-Path $PSScriptRoot 'mcp-root.local.txt'
    if (Test-Path -LiteralPath $localConfig -PathType Leaf) {
        $McpRoot = [IO.File]::ReadAllText($localConfig).Trim()
    }
}
if ([string]::IsNullOrWhiteSpace($McpRoot) -or ![IO.Path]::IsPathRooted($McpRoot)) {
    throw 'Pass the absolute path of your trusted MCP installation via -McpRoot or CUBASE_MCP_ROOT.'
}
$McpRoot = (Resolve-Path -LiteralPath $McpRoot).ProviderPath
$exe = Join-Path $McpRoot 'CubaseMCP.exe'
$call = Join-Path $McpRoot 'Invoke-Cubase.ps1'
if (!(Test-Path -LiteralPath $exe -PathType Leaf)) { throw "Missing Cubase MCP executable: $exe" }

# A schema query never dispatches tools/call, even for a tool that can record.
if ($PSBoundParameters.ContainsKey('Schema')) {
    if (!$Schema.Count) { throw 'Provide a tool name.' }
    $request = '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}'
    $response = $request | & $exe | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0 -or !$response.result.tools) { throw 'Unable to read MCP tools/list.' }
    $result = foreach ($key in $Schema) {
        $name = 'cubase_' + ($key -replace '^cubase_', '')
        $match = @($response.result.tools | Where-Object { $_.name -ceq $name })
        if ($match.Count -ne 1) { throw "Unknown Cubase MCP tool: $key" }
        $match[0]
    }
    $result
    return
}

if (!(Test-Path -LiteralPath $call -PathType Leaf)) { throw "Missing PowerShell entry point: $call" }
function Test-CubaseIdleState($State) {
    return ($State.active -eq $true -and $State.stopped -eq 1 -and
        $State.playing -eq 0 -and $State.recording -eq 0 -and !$State.takeId)
}
$status = & $call status
$report = [ordered]@{
    state = $status
    selected = $null
    armedInBank = $null
    possiblyTruncated = $null
    target = $null
    slots = $null
    note = 'Mixer bank only. Check the active project, hidden tracks, input routing and events in Cubase.'
}
if (!(Test-CubaseIdleState $status)) {
    $report.note = 'No active idle project. No further inspection performed.'
    return [pscustomobject]$report
}
$snapshot = & $call project_snapshot
$report.state = $snapshot.state
$report.possiblyTruncated = $snapshot.possiblyTruncated
$report.selected = @($snapshot.channels | Where-Object { $_.selected -eq 1 })
$report.armedInBank = @($snapshot.channels | Where-Object { $_.armed -eq 1 })
$row = $report.selected[0]
if (!(Test-CubaseIdleState $snapshot.state)) {
    $report.note = 'Transport changed during inspection. Recheck the project.'
} elseif ($snapshot.state.bridge -ne 4 -or $snapshot.state.racks -ne 17) {
    $report.note = 'Check StudioBridge 4 in Cubase MIDI Remote. Plug-in slots unavailable.'
} elseif ($report.selected.Count -ne 1 -or !$row.uid -or !$row.name -or $row.name -cne $snapshot.state.track) {
    $report.note = 'No unique matching selection. Verify the intended channel in Cubase.'
} else {
    $target = @{slot=$row.slot; track=$row.name; uid=$row.uid}
    $chain = & $call fx_chain $target
    if ($chain.uid -cne $row.uid -or $chain.track -cne $row.name -or $chain.slots.Count -ne 17) {
        throw 'Incomplete or changed plug-in chain. Check the active project again.'
    }
    $report.slots = $chain.slots
    $usable = @($chain.slots | Where-Object { $_.object -gt 0 })
    if (!$usable.Count) {
        $report.note = 'No usable plug-in slot IDs. Check the channel type and routed instrument or audio return. Use offline search for now.'
    } else {
        $report.target = $target
        if ($usable.Count -lt $chain.slots.Count) {
            $report.note = 'Some slots have no usable object ID. Check the intended slot and its live menu before use.'
        }
    }
}
[pscustomobject]$report
