# 音色与效果

## 查询与装载

- `preset_search` 按路径关键词和 extension 找文件，检查 exists、授权与采样。`instrument_catalog` 全量重建才用 `refresh=true` 和完整 roots。`instrument_list`、`fx_list` 缓存可能漏内置效果，插入前停止并对目标槽查 `live=true`，核对厂商、版本、格式、名称与 pluginUID。
- `fx_chain` 的 index 0 是乐器，1–16 是插入。插件目标为通道目标加 `index,object,name`，现用名称取 `identity[0]`。object 为 0 或 `no_collection_for_slot` 时查实际 MIDI 输出、乐器或音频返回通道，不当作空槽。
- `instrument_create` 加 `confirm=true` 请求建轨对话框，在界面核实音源、数量、输入和建轨结果。`instrument_load` 或 `fx_insert` 指定槽对象与实时新 name、pluginUID，插入只用空槽，乐器优先空槽。授权替换乐器才传旧名 previous、旧 node 和 `confirm=true`。`fx_remove` 核当前 node 并传 `confirm=true`。保护 Multi 和未存设置，处理提示后重读链。
- `plugin_editor`、`fx_bypass` 传当前 expected、新 value（1 打开或旁通）。`preset_load`、`fx_preset` 用索引绝对 file。仅 file 模式 `uiRequired=true` 时在目标编辑器选文件，如 Kontakt 选 .nki，Pro-Q 选 .ffp。核标题、通道、缺样、进度、参数和试奏。仅打开窗口不能算加载成功。

## 参数与复听

1. `plugin_parameters` 或 `fx_parameters` 读 node 和参数。limit 1–12，query 空页若有 next 仍接作 offset。关自动化写入，确认未锁，留旧值。`plugin_set` 或 `fx_set` 保持槽 index，传目标、node、参数的 `parameter=index,tag,title,expected=value` 与新归一化 value。核 verified、actual.display 和物理单位，恢复前重读。
2. `preset_save` 传 label 及 1–64 个参数序号 parameters，只存公开参数。`preset_search` 用 `extension=mcp` 查 id，加载先看 planned，再 `confirm=true`，核 loaded、verified、changed。`loaded=false` 可能是预演或部分写入，查回读。
3. `fx_compare` 会切换旁通。确认安全音量、停止、秒显示、关循环、节拍器与自动化写入。传效果目标、`confirm=true`、tail，二选一传时间线 seconds（可加 start_seconds）或试奏 notes、channel、input_confirmed。变速工程不用小节换算。按[试听方法](playback-midi.md)听同段同尾长的 `matched.bypassed` 和 `matched.active`，按含尾音全段 RMS 匹配。查原始两段 path 是否削波及 restored、原旁通和光标。
