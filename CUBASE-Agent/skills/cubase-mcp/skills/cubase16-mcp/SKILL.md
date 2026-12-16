---
name: cubase16-mcp
description: 用 Windows Cubase 16 MCP 操作实际工程。适用于播放、MOTU 试听、找音色、配乐编曲、MIDI 实录与回读、拟真技法、VST 调参、混音母带、制谱校谱、排练及工程音画交付。纯理论讨论无需使用。
---

# Cubase 16 MCP

先核对最新要求、活动工程窗口和 `status`。正在录音或状态未知时不动走带。只要求播放时直接 `transport` 的 `action=play`，按需 stop，不录音、不导出。需判断听感先实听，按要求交付或查离线渲染才导出音频。

## 按任务读取

- [回放与录入](references/playback-midi.md) — 回录、试奏、实录或生成文件。
- [音色与效果](references/instruments-fx.md) — 搜库、换插件、调参、预设与等电平 A/B。
- [制作](references/production.md) — 动机、配器、拟真、混音母带、音画交付与发布。
- [制谱与回读](references/notation.md) — MIDI 验证、总谱分谱、排练版与打包。

## 共用检查

1. 沿用 `cubase14` 连接。短名对应 `cubase_` 前缀。3.0 有 36 个工具。旧会话不足 36 个工具时，缺失功能及实录均从已核实的 MCP 目录用 `.\Invoke-Cubase.ps1 project_snapshot` 等价调用，参数用哈希表。可运行 [只读脚本](scripts/Get-CubaseContext.ps1) 加 `-McpRoot` 指定该目录的绝对路径，另加 `-Schema fx_set,fx_compare` 只查定义。
2. 实时操作需 `active=true`，插件需 `bridge=4`、`racks=17`。异常查 MIDI Remote 的 Codex StudioBridge 和双向 Codex Bridge B。`diagnostics` 只辅助查进程端口，离线仍可搜预设、读 MIDI。
3. 改动前查 `project_snapshot` 的选中与待录，按工具定义传参，插件及短句通道目标为 `slot,uid,track`（track 取 name）。跨工程可全同。快照可能截断、漏隐藏轨及文件夹，不含音符。换工程、轨、插件或重载后重查目标及 `fx_chain` 的 object、名称和参数 node。
4. 在授权范围内续做，保留旧版，只改受影响内容。满足条件才填确认标志。先记原状态，弹窗、超时或失败先查是否仍在执行及实际写入，待停稳后重查目标，勿盲重试或假定已恢复。临时旁通、独奏和光标等恢复后核对。分别说明试奏、录入、保存、导出及回读证据和未验项。
