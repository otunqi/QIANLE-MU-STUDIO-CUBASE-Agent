# 回放与录入

## 听工程

停止、未录音、关循环、主显示秒。`listen` 用 `seconds=2–45`、`tail=0–5`。从光标或已核实的 `start_seconds` 开始。仅恒速、固定拍号且第一小节在零秒时用 `bar` 和 `quarter_beats_per_bar`（4/4 填 4）。保留新位置才用 `seek`。

只用 `Loopback (MOTU M Series)`，不切 Mix 或麦克风。若有备用 `.\work\motu-check.ps1 24`，主回录失败时可用 `exec_command` 以 `yield_time_ms=1000` 启动。见 Started 且仍在运行就用 transport 播放，段末停本次播放并留尾音，再用 `write_stdin` 收结果。长段加时，核对录放重叠。

Node 读本次文件为 Buffer b。对 MCP 固定头 WAV 导入 [checkMotu](../scripts/check-motu.mjs)，用 `checkMotu(b,最短秒数)` 检查 RIFF、帧、48 kHz 双声道 PCM16、时长和静音。对照底噪查逐秒左右峰值、释放尾音与系统声。无信号查采样、监听及路由。Node REPL 用 `await nodeRepl.emitAudio('data:audio/wav;base64,'+b.toString('base64'))` 试听实际文件 Buffer，转交 audio 块。未听到只报检查结果和限制。

## 试奏到实录

1. 在 Cubase 确认乐器、唯一选中且待录的未静音乐器轨（含隐藏轨）、录音模式和输入。`notes_port` 查建 Codex Notes A → B，勿用 Bridge 演奏。`possiblyTruncated=true`、隐藏轨或独占输入未核清时连试奏也暂停。All MIDI Inputs 排除串录再设 `input_confirmed=true`。
2. 同上停播条件，另须恒速、关节拍器。`notes` 为 [起拍,时值,音高,力度] 列表，`cc` 为 [起拍,编号,值] 列表，从 0 按四分音符计。`channel` 1–16，短句 ≤18 秒，`tail` 0–4 秒。`offset_ms` 默认 0，不跨工程套用。
3. `take_listen` 传通道目标、上述演奏参数及 `mode=preview`。或 `instrument_audition` 加乐器 object、真实 name，可加新 node，不传 mode、index。核 `recorded=false`，听 `path`。
4. 要求实录时不导入。确认起点 ≥2 秒，按上述秒或小节定位。在界面查整句及前后各 2 秒空白，排除穿入穿出、预备拍干扰，再用 `mode=record` 和 `range_confirmed=true`。执行中不切轨、不碰走带。只停止本次录音，查 `recordingStopped`、时间线事件，听 `playback.path`。超时先查工程是否已有事件，回放失败也可能已录入。另行保存，`midiReadbackVerified=false` 时未逐音验证，见[回读](notation.md)。改录优先换空位。用户已录音且仅要求发送演奏时用 `midi_perform` 加 `during_recording=true`（不传 uid），不碰录音开关。

只需文件用 `midi_create` 传 bpm、notes（单轨 480 PPQ）。`import_dialog` 仅请求对话框，先排除重复，再核文件、位置、轨道及实际事件。
