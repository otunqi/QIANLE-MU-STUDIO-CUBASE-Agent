---
name: cubase-arrangement
description: Cubase 编曲（写前奏/伴奏/弦乐/配器、MIDI 写入与表情自动化）。用户说"编曲""写前奏""写弦乐""配器""帮我编/写一段""用 XX 音源写"时使用。与贴唱混音（tiechang-mixagent）互补：本技能管写音符与表情，混音流程走 tiechang-mixagent。依赖 Cubase 15 + cubase-ai-bridge（C:\Users\Administrator\Doubao\cubase-ai\cb.cmd）。
---

# Cubase 编曲（写音符 + 表情自动化）

一句话：**先看工程现状（已有和声、段落、要保留的轨道和空间），再按乐器法写单声部/多声部，写完立刻回读核对音符与控制器。** 混音交给 tiechang-mixagent，不要在本技能里做 EQ/压缩。

## 铁律（用户 2026-12-16 定）

**写音符前，先上网查这次用的音源的说明书/教程，学明白再动手。** 每个音源都有自己的键位开关、CC 编号、连奏延迟、力度层、限制（比如 CSS 的 CC1/CC11/CC2、legato 延迟补偿、和弦要关 legato），不查就写等于瞎编。查完把结论写进本文件"音源速查"里，下次直接用。

## 开工前要问的（缺了容易白干）

1. 写哪个乐器轨/音源（比如 KEY 用钢琴、V1/V2/VA/VC 用 CSS 弦乐）
2. 写第几小节到第几小节（数清工程现有段落；前奏/主歌开头在哪一小节）
3. 风格与参考（缓慢悠扬 / 进行曲 / 流行…；有参考曲先听结构）
4. 有没有要保留的位置（例如给别的声部留空、留气口）

用户已说清楚的不要重复问。用户要求"只执行不思考"时直接动手，做完再核对。

## 工具环境

- 桥：`C:\Users\Administrator\Doubao\cubase-ai\cb.cmd`；Python：`C:\Users\Administrator\Doubao\cubase-ai\cubase-ai-bridge\.venv\Scripts\python.exe`
- 库：`sys.path.insert(0, r"C:\Users\Administrator\Doubao\cubase-ai\cubase-ai-bridge")`
  - `client.BridgeClient().ensure()`、`ProjectOps(client)._ops()`、`ComposeOps`、`ArrangementOps`、`MediaOps`
- 坐标：Cubase 位置写法 `小节.拍.十六分.拍内 tick`（1 小节 = 4 拍 = 16 个十六分 = 1920 tick，1 拍 = 480 tick）；**音名用 C3 = MIDI 60**（Cubase 与 MIDI 编号差一个八度，解读回读结果时注意）。
- 节拍换算：`ticks = round(毫秒 × BPM × 480 / 60000)`；例如 67 BPM 下 250 ms ≈ 134 tick。

## 写 MIDI 的标准流程（已实测）

1. 读现状：`arr.read(tracks=[...], from_bar=1, to_bar=N, notes="all", max_notes=10**5, markers=False)`，看已有音符、和声、段落起点。
2. 构造 MIDI：`midi_file_tracks([{"name": track, "notes": [(tick_on, tick_off, pitch, vel, 0)], "events": [(tick, mido.Message("control_change", channel=0, control=cc, value=v))]}], bpm, (4, 4))`，事件里可以写 CC（CC1/CC11/CC2/CC64 都会随搬运落到目标轨）。
3. `media.import_midi(path)` —— 会在混音台新建一个临时 HALion `HSSE Main (n)` 乐器 + 一条叫 `ai_write` 的 MIDI 轨，音符在 `ai_write` 上。
   - 常报 `Cubase is still busy after 30 s`，**导入其实已经成功**：用 `comp._mixer(ops)` 确认出现 `ai_write` 就继续，不要重导（重导会多出 HSSE 乐器）。
4. 导入后经常弹出一个 `钢琴卷帘窗：KEY` 窗口挡住 DAWproject 导出。先关掉：`win32gui.FindWindow(None, "钢琴卷帘窗：KEY")` → `PostMessage(h, WM_CLOSE, 0, 0)`，等 1 秒。
5. 搬运音符到目标轨：
   - `ops.run_command("Edit/Select None")`
   - 自写 `select_only("ai_write")`：`direct.set_flag(id, 4000, True)` 并轮询确认只有它为 True（`real_mixer() = [c for c in comp._mixer(ops) if c["id"]>0 and c["type"] not in ("output","vst mixer")]`）
   - `ops.run_command("Edit/Select All on Tracks")`
   - `select_only("V1")`（目标轨）
   - `ops.run_command("Edit/Move to Selected Track")`，等 1.5 秒
6. 回读核对：`arr.read(tracks=[目标], from_bar=1, to_bar=N)`，确认音数、音高、起始位置（提前过 SHIFT 的音会落在 `x.4.3.106` 这种位置，是正常的）。再核对 CC：`arr.track_content(ops, name)["events"]`，数一下 tick<段尾 的 CC1/CC11/CC2 条数。
7. 删临时轨：`pm.remove_track("ai_write", confirm=True)`（搬运是复制语义，原数据还在，不删会留一条重复轨）。
8. 清临时乐器（GUI，最多每写一轨多一个 `HSSE Main (n)`）：
   - `ops.run_command("Devices/VST Instruments")` 打开"VST 乐器"窗口（一般 rect 1167,384–1393,648）
   - 用滚轮脚本在该窗口列表里滚到底，截图（放大 3 倍看）找到 `HALnSSE` 那几行；
   - 点击该行名字 → 弹出乐器菜单 → 滚轮滚到顶 → 点"无 VST 乐器" → 若弹"放弃所有对 HALion Sonic SE 的更改吗？"点"放弃"；
   - 每删一个列表行号会变，删完一个重新滚到底截图再删下一个；
   - 结束后关掉窗口，确认混音台只剩原有通道。

### 桥超时处理

- `BridgeTimeout: no answer from Cubase for 'cmd'`：多半是编辑器窗口/对话框挡着，先关窗再重试；重试 3–4 次、间隔 4 秒。
- `arr.read` 报 `exporting DAWproject: Cubase did not open its save picker`：同样是编辑器窗口挡着，关 `钢琴卷帘窗：KEY` 后重试。

## 编曲写作原则（《歌唱祖国》前奏实战总结）

- **和声跟着已有声部走**：先读出钢琴/和弦轨每小节的和弦（Cadd9 → G/B → Am7 → Fmaj7 → G7 → C），弦乐按同一和声铺，转位低音（G/B、Fmaj7）也要写对，最后一小节落回主和弦收住。
- **按角色分轨**：V1 旋律、V2 内声部/八度呼应、VA 中声部填充、VC 低音线；每轨 mono、长音铺底，别写满，给后续声部（主歌、鼓、人声）留空间。
- **前奏要"悠扬"**：长音为主、级进为主，大跳只出现在高点；两句间留呼吸（音尾少拖过小节线太多）。
- **留气口**：段落把最后长音收在目标小节内，段尾到下一段开头留 50–100 tick 空白，不压到主歌第一拍。
- **表情不是音量**：动态（CC1）画成弧线，有起伏、高点、回落；音量（CC11）只做整体定位（前奏偏小），不要代替动态画锯齿。
- 写前先量：音符时长 = 小节线 tick 差（例如第 2 小节 1920 → 第 3 小节 3840 等于 1920 tick）。

## 新音源标准动作（写音符前必须做）

1. 确认这次用的是什么音源/插件（工程轨上装的、或用户指定的，如 CSS = Cinematic Studio Strings、Kontakt 里某个库、HALion、Omnisphere…）。
2. `general_search` 查"音源名 + manual / 说明书 / 教程 / 键位 / CC"，至少看清这几项：
   - 键位开关（Keyswitch）都是哪个音、对应什么技法
   - 表情/动态/音量/颤音/踏板各是哪个 CC，默认值能不能改
   - 连奏（legato）有没有延迟、按力度分层多少毫秒，要不要提前
   - 长音要不要画 CC，不画会不会成死音
   - 限制（是否单声部、和弦要关什么、哪些技法不能叠加）
3. 把学到的写进本文件"音源速查"里（新开一个小节），再按"写 MIDI 的标准流程"写。
4. 查不到说明就先把插件面板截图看一眼（至少确认 CC 编号和 Legato 开关位置），或告诉用户没查到、问有没有说明书。

## CSS（Cinematic Studio Strings）用法速查

**键位开关（Keyswitch，默认）**：C0 Sustain/Legato、C#0 Tremolo、D0 Measured Tremolo、D#0 Trills、E0 Harmonic、F0 Staccato、F#0 Marcato、G0 Pizzicato。UI 上 Legato 开关默认开，Con sordino 分开关。

**CC58 = 键位开关替代**（0–5 标准连奏、6–10 高级连奏、11–15 Spiccato、16–20 Staccatissimo、21–25 Staccato、26–30 Sfz、31–35 Pizz、51–55 Harmonics、56–60 Tremolo、61–65 Measured Trem、76–80 Legato On、81–85 Legato Off、86–90 Con Sordino On、91–95 Con Sordino Off）。用 CC58 的好处是跳着播放也能追上状态。

**三个核心控制器**：
- **CC1 = 动态（主表情）**：四层动态平滑渐变，长音必须有 CC1 曲线，否则听着像 MIDI 死音。高声部前奏峰值可到 70–86，低声部 50–70。
- **CC11 = 音量**：独立于推子，用于整体定位（前缀 90–100 左右），可与 CC1 分开画。
- **CC2 = 颤音 x-fade**：从 20–50 渐变到 50–86，长音越到后面越浓。

**Legato 模式（两条硬规矩）**：
- Legato 开着时**只能写单旋律声部**，写和弦必须关 Legato（CC58 值 81–85，或在插件面板上点掉 Legato 开关；写完再发 76–80 开回来）。
- 连奏过渡有延迟，必须把后一个音**提前**：
  - 标准模式：vel 21–63 = medium（约 250 ms）、vel 64–127 = fast（约 100 ms）、vel ≤20 = portamento 滑音
  - 高级模式：vel 21–64 = slow（约 333 ms）、65–100 = medium（250 ms）、101–127 = fast（100 ms）
- 做法：除句首音外，每个音起始 = 名义位置 − SHIFT（如 250 ms @ 67 BPM = 134 tick）；前一个音尾多伸 OVL（30 tick 左右）与下一个音重叠，触发 legato 而非两个独立起音。
- 同音反复靠 CC64（延音踏板）触发 re-bow，本次前奏未用到。

**本机实际用法（已验证）**：MIDI 里写 CC1/CC11/CC2（每 60 tick 取一点做平滑折线），导入后跟音符一起落到目标轨；CC1 峰谷：前奏从 22–28 起，渐强到 70–86，句尾回落到 40–52。

## 《歌唱祖国》前奏案例存档（2026-12-16，67 BPM 4/4，工程 "AI"）

- 钢琴 KEY：第 2–5 小节前奏（Cadd9 / G/B / Am7 / Fmaj7→G7），第 6 小节用户加 1 级 C 和弦，第 7 小节主歌开始。弦乐写第 2–6 小节，落到第 6 小节 C。
- V1（5 音）：74→3840–5760，72→5760–7680，69→7680–8640，71→8640–9600，72→9600–11100；vel [55,58,52,55,58]；CC1 (3840,28)…(9600,83)(10200,86)(10600,78)(10900,62)(11100,52)
- V2（6 音）：64→1920–3840，62→3840–5760，64→5760–7680，65→7680–8640，62→8640–9600，64→9600–11100；vel [46,48,50,50,46,48]；CC1 24→74→44
- VA（4 音）：55→1920–5760，60→5760–8640，59→8640–9600，60→9600–11100；vel [44,46,44,46]；CC1 22→68→40
- VC（6 音）：48→1920–3840，47→3840–5760，45→5760–7680，41→7680–8640，43→8640–9600，48→9600–11100；vel [48,50,52,54,50,52]；CC1 26→76→40
- 统一 SHIFT=134 tick（250 ms），OVL=30 tick，段尾 11100（下一句弱起 11156 前留 56 tick 空白）。
- 结果：四轨前奏分别 5/6/4/6 个音 + 原段落 4/5/8/6 个音完好；CC 事件数 V1 (CC1 123/CC11 122/CC2 122)、其余三轨 (155/154/154)。

## 交付前核对清单

- [ ] `arr.read` 回读：每轨音数、音高、起始位置是否对，原有音符未被改动（总音数 = 新写 + 原有）
- [ ] `track_content` 回读 CC1/CC11/CC2 条数 > 0
- [ ] 临时轨 `ai_write` 已删；混音台只剩原有通道（无 `HSSE Main (n)`）
- [ ] 钢琴卷帘窗 / VST 乐器窗口已关闭
- [ ] 告知用户改动未保存（工程在内存里），让用户试听保存

## 学习接口（持续更新本技能）

- 用户喂混音/编曲视频或文章：先精读提炼，确认是编曲类就更新本文件对应章节（CSS 用法 / 写作原则 / 案例）；混音类写进 `C:\Users\Administrator\Desktop\Agent\CUBASE-Agent\混音学习库\`（00-索引.md 登记 + 笔记/YYYYMMDD-作者-主题.md）。
- 遇到新音源（不是 CSS）：先查该音源说明书/教程的键位、CC 编号、连奏延迟，再按上面同一套流程写，结论补到"其他音源"小节。