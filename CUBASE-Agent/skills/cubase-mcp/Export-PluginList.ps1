# Read the active Cubase slot menus. No selection, transport, or plug-in changes.
$ErrorActionPreference = 'Stop'
$call = Join-Path $PSScriptRoot 'Invoke-Cubase.ps1'
$state = & $call project_snapshot
$selected = @($state.channels | Where-Object { $_.selected -eq 1 })
if ($selected.Count -ne 1 -or !$selected[0].instrument[0] -or $state.state.stopped -ne 1 -or $state.state.recording -ne 0) {
    throw 'Select a single instrument channel in a stopped project first.'
}
$target = @{ slot=$selected[0].slot; track=$selected[0].name; uid=$selected[0].uid }
$instance = (& $call instrument_info $target).object
function ConvertTo-TableCell([string]$Value) {
    return [Net.WebUtility]::HtmlEncode(($Value -replace '[\r\n]+',' ')).Replace('|','&#124;')
}
$lines = [Collections.Generic.List[string]]::new()
$lines.Add('# Cubase 16 插件清单')
$lines.Add('')
$lines.Add('读取日期为 ' + (Get-Date -Format 'yyyy-MM-dd') + '。清单来自当前所选乐器轨的乐器槽和第一个插入槽。不同通道格式和插件集合会影响结果。表中列出可选条目，未逐个验证加载或授权。')
$lines.Add('')
foreach ($tool in @('instrument_list','fx_list')) {
    $label = if ($tool -eq 'instrument_list') { '乐器' } else { '插入效果' }
    $items = [Collections.Generic.List[object]]::new()
    $total = -1
    $collection = ''
    do {
        $options = $target + @{ live=$true; offset=$items.Count; limit=10 }
        try { $page = & $call $tool $options }
        catch {
            if ($_.Exception.Message -notmatch 'response_too_large') { throw }
            $options.limit = 3
            $page = & $call $tool $options
        }
        if ($total -lt 0) { $total = $page.total; $collection = $page.collection }
        if ($page.total -ne $total -or $page.collection -ne $collection -or $page.offset -ne $items.Count) {
            throw 'Plug-in collection changed during scan'
        }
        if ($total -gt 0 -and !$page.plugins.Count) { throw 'Missing plug-in page' }
        foreach ($item in $page.plugins) { $items.Add($item) }
    } while ($items.Count -lt $total)
    if ($items.Count -ne $total) { throw 'Incomplete list' }
    $lines.Add("## $label · $total 项")
    $lines.Add('')
    $lines.Add('当前集合为「' + (ConvertTo-TableCell $collection) + '」。')
    $lines.Add('')
    $lines.Add('| 厂商 | 插件 | 类别 | 版本 | 格式 |')
    $lines.Add('|---|---|---|---|---|')
    foreach ($item in ($items | Sort-Object vendor,name,format)) {
        $cells = @('vendor','name','category','version','format') | ForEach-Object { ConvertTo-TableCell $item.$_ }
        $lines.Add('| ' + ($cells -join ' | ') + ' |')
    }
    $lines.Add('')
}
if ((& $call instrument_info $target).object -ne $instance) { throw 'Project or selection changed' }
$directory = Join-Path $PSScriptRoot 'Catalog'
[void][IO.Directory]::CreateDirectory($directory)
$out = Join-Path $directory 'Cubase16-Plugins.md'
[IO.File]::WriteAllLines($out,$lines,[Text.UTF8Encoding]::new($false))
Get-Item -LiteralPath $out | Select-Object FullName,Length
