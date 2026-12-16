## 3.0 音源和混音

### 确认工程，查找插件

下列命令只读。先在 Cubase 核实当前激活的工程，停止播放和录音，选中一条乐器轨。轨道名可能保留换音源前的名称。两个工程甚至会出现相同的 slot、uid 和轨道名。工具使用返回的运行时对象 ID 进一步校验。切换工程、轨道、更换插件或重新加载脚本后应重新读取。

```powershell
$s = .\Invoke-Cubase.ps1 project_snapshot
$sel = @($s.channels | Where-Object { $_.selected -eq 1 })
if ($sel.Count -ne 1 -or $s.state.stopped -ne 1 -or $s.state.recording -ne 0) { throw '核对工程和选中轨' }
$t = @{slot=$sel[0].slot; track=$sel[0].name; uid=$sel[0].uid}
$chain = .\Invoke-Cubase.ps1 fx_chain $t
$chain.slots | Format-Table index,object,identity,bypass,editor,write
$ins = .\Invoke-Cubase.ps1 instrument_info $t
.\Invoke-Cubase.ps1 instrument_list ($t + @{live=$true;query='Ample'})
.\Invoke-Cubase.ps1 fx_list ($t + @{live=$true;index=1;query='Pro-Q'})
.\Invoke-Cubase.ps1 preset_search @{extension='nki';query='Elysium Harp Lite'}
```

- `instrument_list` 和 `fx_list` 默认查本地 VST2/VST3 缓存，过滤磁盘上已不存在的路径，默认每页 24 条。内置效果可能没有独立缓存条目。`live=true` 从当前槽位在 Cubase 中的插件集合取值，默认每页 6 条，最多 12 条。以这里的完整名称、格式和 `pluginUID` 为准。有重名时核对厂商与版本。`offset` 从零开始。运行 `.\Export-PluginList.ps1` 可更新本机清单。
- `instrument_catalog` 查看已索引的目录和格式计数。`preset_search` 按全路径检索，空格分隔多个关键词，`extension` 可用 nki、nksn、ffp、vstpreset、prt_omn、arturia、acpstate 或 mcp。默认每页 16 条，最多 100 条。显示候选路径与文件是否存在。索引不检查授权、音色兼容性或采样完整性。
- 需要更新时，先检查 `Catalog/roots.txt`。`.\Invoke-Cubase.ps1 instrument_catalog @{refresh=$true;roots=@(Get-Content -LiteralPath .\Catalog\roots.txt -Encoding UTF8)}` 从给定的 1–80 个本机固定盘目录完整重建索引。不会扫描整盘根目录，跳过链接、常见采样目录和不可访问项。返回 `skipped` 供核对。索引只保存在本机。

### 选择乐器和效果

每个目标由 `slot, track, uid` 定位选中通道，`index` 指定插件槽，`object` 是 `fx_chain` 返回的槽对象，`name` 是插件全名。操作期间不要切换窗口对应的工程或改变路由。所有插件写入都在停止状态下发起。先检查是否有自动化写入、已有音色和未保存设置。

| 工具 | 使用方式 |
|---|---|
| `instrument_create` | `confirm=true` 请求添加乐器轨，在 Cubase 对话框中选择音源与轨道数，然后重读快照。返回 `created=false` 时仅确认发出了对话框请求。 |
| `instrument_load` | 对乐器槽 `index=0` 传入新插件的 `name, pluginUID` 和当前槽对象。替换已有乐器可能丢失其内部设置，需明确要替换时再传 `previous` 旧名称、当前参数页 `node` 及 `confirm=true`。 |
| `fx_insert` | 从 `fx_chain` 选空的 1–16 号插入槽，传入实时菜单的 `name, pluginUID` 及空槽的 `object`。不能覆盖已占用的插槽。 |
| `fx_remove` | 只移除指定效果，需当前 `node` 和 `confirm=true`。Cubase 可能直接弹出是否放弃参数更改的提示。确认目标后处理。 |
| `plugin_editor` 与 `fx_bypass` | 分别控制编辑器开关和效果旁通。传当前 `expected` 和目标 `value`，均为 0 或 1。旁通值 1 表示跳过效果。 |
| `plugin_parameters` 与 `fx_parameters` | 读取参数及 `node`。可按 `query` 筛选参数标题。每页最多返回 12 条，搜索每次最多扫描 256 项，结果为空且 `next` 非空时仍需用它作为 `offset` 继续。 |
| `plugin_set` 与 `fx_set` | 回传目标及 `node, parameter, tag, title, expected, value`。`parameter` 是参数条目的 index。使用 0 到 1 的归一化值，dB、Hz 等以 `actual.display` 为准。当前值变化、节点不匹配或参数锁定会中止。遇到离散值量化先看 `verified` 与 `actual`。 |

读取第一个插入效果的输出电平可以复用上面的变量。

```powershell
$slot = $chain.slots[1]
if (!$slot.identity[0]) { throw '第一槽为空' }
$fx = $t + @{index=1;object=$slot.object;name=$slot.identity[0]}
$page = .\Invoke-Cubase.ps1 fx_parameters ($fx + @{query='Output Level'})
$page.parameters | Format-Table index,tag,title,value,display,units
```

### 预设、自动复用与试听

- 使用 `preset_load` 或 `fx_preset` 加 `file` 时传入索引中的完整路径。工具检查目标、文件和部分厂商限制，打开对应编辑器，给出 `search` 和 `next`。`uiRequired=true`、`loaded=false` 表示还需由 Codex 操作插件界面。Kontakt 通过 Load 选取 .nki，核对机架名称、采样加载及 MIDI 通道。Pro-Q 4 可按路径中的分类和文件名选预设，再回读频段。厂商私有浏览器、授权和缺失采样不能通过通用参数接口解决。
- `preset_save` 接受目标、`label` 和 `parameters` 指定的 1–64 个参数序号，存入 `Presets`。`preset_search` 传 `extension=mcp` 找回 ID。`preset_load` 或 `fx_preset` 传 `id` 默认返回待修改项，检查后加 `confirm=true` 执行。要求插件、版本、格式和参数映射一致。结束时复查整组参数。`loaded=false` 时检查 `changed` 等字段，部分参数可能已生效。参数预设不包含采样、完整音色或插件未公开的状态。
- `instrument_audition` 接收通道目标、`instrument_info` 的 `object` 和 `name=identity[0]`，可加 `node`。核对唯一待录轨、隐藏轨和输入后，传 `input_confirmed=true`、`channel`、`notes` 和可选的 `cc, tail`。试奏只回录监听声，不向时间线写入。格式与下节 preview 一致。加载大音源后先等采样就绪，信号过低时检查路由与插件状态。
- `fx_compare` 传入插入效果目标及 `confirm=true`。传 `seconds` 和可选 `start_seconds` 对比时间线，或传 `notes, channel, input_confirmed` 对比试奏。使用安全监听音量，主显示为秒，关闭循环、自动化写入和节拍器。先旁通，再启用，最后尝试恢复原旁通状态并核对光标。`bypassed.path` 与 `active.path` 保留原始回录。`matched.bypassed` 和 `matched.active` 按两段完整音频的双声道 RMS 匹配，只衰减较响的一段，包含尾音，未做 LUFS 匹配。用实际音频判断听感，留意其他系统声音。
- 长时间加载、弹窗或通讯超时后先检查 Cubase、`status` 与 `fx_chain`。不得直接重复写入。工具不自动保存工程。

## 兼容 2.2 的回放和录入功能

### 试奏、实录和回听

`cubase_take_listen` 在选中的乐器轨上演奏短句。preview 保持工程停止，捕获现场试奏。record 定位到目标前 2 秒，启动 Cubase 录音，按时间线发送 MIDI，停止本次录音，再从目标前 0.25 秒回放并用 MOTU Loopback 实录。正常结束会尝试还原光标。两种模式均不保存工程。调用可能耗时数十秒。

1. 先查 status 和 project_snapshot，核实活动工程、唯一选中且待录的未静音乐器、name、uid、slot。目标轨需能接收 Codex Notes B，排除其他输入、额外待录轨及隐藏轨干扰。手动确认后才传 input_confirmed。桥接脚本只能检查它能看到的通道。
2. 主显示用秒，恒速，停止播放和录音，关闭循环及节拍器。notes 与 cc 采用 midi_perform 格式，最长 18 秒，tail 为 0–4 秒。preview 返回 path。先试听并确认音源路由。
3. 写入前核实录音模式、关闭可能干扰的预备拍和穿入穿出，确认整句及前后各 2 秒为空。再传 mode=record 和 range_confirmed=true。起点至少为第 2 秒，传 start_seconds 或 bar 与 quarter_beats_per_bar，后者要求小节从零秒开始且拍号固定。offset_ms 范围 ±50，正值推迟。切勿在执行中切换轨道或改动播放控制。
4. record 返回 playback.path，需实际回听。回录可能包含其他系统声音。工具按本次标识请求停录，桥接脚本在时间线超过预定范围时也会尝试停录。异常或超时先检查状态和工程，回听失败时录音可能已经写入。midiReadbackVerified 固定为 false，逐音核验需另行导出 MIDI。修改乐句时另选空白位置录入。

### 定时录入

`cubase_midi_perform` 保留即时试奏和录入。定时模式要求已进入录音、关闭循环、主显示为秒、速度固定。设置 during_recording=true，传 start_seconds 或 bar 加 quarter_beats_per_bar，后者假设工程从零秒第一小节开始、拍号固定。建议在目标前 6–15 秒调用，完成通道扫描后等待上限 20 秒。调度器检查播放位置、速度、录音状态、轨道名和通道 UID。目标已过或时间反馈不稳定时会拒绝发送。offset_ms 在 -50 至 50 之间，正值推迟，默认 0。参数改变后应重新连接 MCP 或用 Invoke-Cubase.ps1。

此工具不负责启动或停止录音。调用者应在录音前核实工程、轨道、路由、范围与录音模式，在完成或失败时结束本次发起的录音。切勿中止用户自己的录音。发送开始后不要切换轨道或改变速度。发送结果只表示端口发送状态。需要核对工程事件时，导出 MIDI 回读，注意定位点范围会改变文件时间原点。
```powershell
$s = .\Invoke-Cubase.ps1 project_snapshot
$s.channels | Format-Table slot,name,instrument,selected,armed,mute,solo
.\Invoke-Cubase.ps1 listen @{seconds=6;bar=39;quarter_beats_per_bar=4;tail=1}
.\Invoke-Cubase.ps1 midi_read @{file='check09.mid';track=1;from_tick=65280;to_tick=80640}
.\Invoke-Cubase.ps1 midi_diff @{before='live08.mid';after='check09.mid'}
```

### 实时操作

- `cubase_project_snapshot` 按每页 4 个槽位查询当前混音台，容量 160。包括通道名、UID、选中、待录、静音、独奏和可用音源信息。返回的是当前混音台通道，文件夹、隐藏轨和编曲事件可能缺失。扫描期间不要切换工程。若 possiblyTruncated 为真，检查是否超出容量。
- `cubase_channel` 要求停止，指定 slot、完整 track 名称、key 和 value。selected 只接受 1，mute 与 solo 接受 0 或 1。切换轨道可能联动待录，操作后重新核对。
- `cubase_seek` 和 `cubase_listen` 使用主时间显示的秒格式。可传 start_seconds，或传从 1 开始的 bar 和每小节四分音符数 quarter_beats_per_bar。后者假定第一小节在零秒、全程恒速固定拍号，不读取速度图。seek 会保留新位置。
- `cubase_listen` 不传位置就从当前光标开始。要求已停止、关闭循环。seconds 取 2–45，tail 取 0–5。录音源为 MOTU Loopback，可能包含其他程序的声音。返回 Listen 下的 WAV 路径和逐秒峰值，尝试恢复并核对光标。信号过低或数据不足时拒绝返回音频。录音为实时时长，留意客户端超时。遇到异常先查 status，再决定是否停止播放。

### MIDI

- `cubase_midi_read` 和 `cubase_midi_diff` 接受 MIDI 或相邻 work 文件夹中的 .mid 文件名。支持格式 0、1，最大 8 MiB。省略 track 返回概览，指定从 0 开始的 track 后按原始 PPQ 返回事件，每页 256 条，用 offset 翻页。时间窗左闭右开。比较按轨道序号和事件多重集进行，忽略元事件与 SysEx，换轨顺序后需先核对名称。
- `cubase_notes_port` 按需创建 Codex Notes A/B。A 端发送，Cubase 乐器轨输入选 B。勿将其与专用的 Bridge 控制端口混用。确保没有其他程序或其他轨道接收该输入。
- `cubase_midi_perform` 为实验功能。先核实仅目标轨选中待录、输入独占接收 Notes B，手动确认路由后才传 input_confirmed=true。提供 slot、track、channel（1–16）、notes（起拍、长度、音高、力度），可选 cc（起拍、控制器、值）。从实际发出时刻起按当前速度演奏，最多 30 秒、4000 个事件。停止时可试奏。during_recording=true 只向已经开始的录音发送，不控制录音开关，不能保证网格对齐。发送可能改变乐器控制器状态。端口测试不能证明录入成功，须另外核对工程事件。无法通过此工具直接读取或覆盖 CPR 里已有的音符。
## 工具

- cubase_status 请求 MIDI Remote 最近一次回调的 BPM、时间显示、播放和录音状态及所选通道，未返回的字段可能为空。
- cubase_transport 控制播放、停止。录音中或录音状态未知时拒绝。写入后再次读取状态。
- cubase_set 控制选中通道的 volume、pan、mute、solo 或全局 cycle、click。音量及声像为 0 至 1，开关使用 0 或 1。通道需提供相符的名称。先确认当前工程和同名通道，注意自动化写入。
- cubase_diagnostics 检查端口并报告可见的 Cubase 进程内存。无法直接检测 ASIO 负载。进程列表为空不代表宿主未运行。
- cubase_midi_create 在 MIDI 子目录生成单轨 MIDI，480 PPQ。每个音符按起拍、时值、音高、力度排列，拍以四分音符为单位，从 0 开始。示例 {"bpm":92.5,"notes":[[0,0.25,60,76],[0.5,0.25,64,82]]}。
- cubase_import_dialog 请求打开 MIDI 导入窗口。需在 Cubase 选择文件、核对位置和目标轨。不能直接读写 CPR 中的任意音符。

该工具只在本地运行，不开放网络服务。专用 SysEx 编号用于匹配回复，不能作为访问认证。仅在可信电脑上使用。本地测试 Test.cjs 使用了模拟宿主状态，不代替现场验收。
