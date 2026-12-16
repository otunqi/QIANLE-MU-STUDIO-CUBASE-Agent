# cubase —— 完整控制 Cubase 的 CLI

一条命令玩转 Cubase：走带、混音台、写 MIDI、编曲、混音、母带、导出交付；随时去 GitHub 找技能装进来用。底层直连 `cubase-ai-bridge` 的 **108 个工具**，不用开任何 MCP 客户端。

- 位置：`C:\Users\Administrator\Desktop\Agent\CUBASE-Agent\cubase.cmd`（别名 `cb.cmd`）
- 依赖：`C:\Users\Administrator\Doubao\cubase-ai\cubase-ai-bridge\.venv`（改路径用 `CUBASE_BRIDGE` 环境变量或 `cubase config set bridge <路径>`）

## 入 PATH（可选，推荐）

把 `CUBASE-Agent` 目录加进用户 PATH，就能在任意终端直接敲 `cubase play`：

```powershell
$p = "C:\Users\Administrator\Desktop\Agent\CUBASE-Agent"
[Environment]::SetEnvironmentVariable("Path", [Environment]::GetEnvironmentVariable("Path","User") + ";$p", "User")
```

重开终端生效。

## 首次接线（3 分钟）

1. 打开 **loopMIDI**（`C:\Program Files (x86)\Tobias Erichsen\loopMIDI\loopMIDI.exe`），确认有 `AIBRIDGE_TO_CUBASE` / `AIBRIDGE_FROM_CUBASE` 两个端口。
2. Cubase → Studio → MIDI Remote Manager，启用脚本 **CubaseAIBridge AIBridge**（脚本安装见 bridge 的 README）。
3. 验证：`cubase doctor` 全绿，然后 `cubase status` 能看到工程和走带。

## 速查表

### 状态与走带

| 命令 | 作用 |
|---|---|
| `cubase` / `cubase status` | 桥接 + 走带状态总览 |
| `cubase doctor` | 环境自检（bridge / 端口 / Cubase 进程） |
| `cubase play` / `cubase stop` / `cubase rec` | 播放 / 停止 / 录音 |
| `cubase cycle` `cubase click` | 循环 / 节拍器开关（不带参数＝取反） |
| `cubase goto 9.1.1.0` | 光标跳转（小节或时间码） |
| `cubase loc 1.1.1.0 9.1.1.0` | 设循环区 |
| `cubase tempo 120` / `cubase tempo` | 设速度 / 看速度 |
| `cubase run "Project/Duplicate Tracks"` / `cubase keys quantize` | 执行 / 搜索 Cubase 快捷键命令 |

### 混音台与轨道

| 命令 | 作用 |
|---|---|
| `cubase mixer` / `cubase mixer --all` | 通道表（音量/声像/静音/独奏） |
| `cubase fader Vocal -3.5` `cubase mute Vocal off` `cubase solo Vocal` `cubase pan Guitar 30` `cubase arm Vocal` | 推子 / 静音 / 独奏 / 声像 / 录音预备 |
| `cubase meters` | 电平快照 |
| `cubase add instrument Bass` `cubase rename "Audio 01" Vocal` `cubase dup Vocal VocalDouble` `cubase rm VocalDouble --yes` | 加轨 / 改名 / 复制 / 删轨 |
| `cubase strip Vocal` `cubase eq Vocal 2 --gain -2 --freq 300` `cubase filter Vocal --lowcut 80` | 通道条 / EQ / 滤波 |
| `cubase send Vocal 1 --level -9` `cubase bus Vocal fx Reverb --plugin Reverence` | 发送 / 建总线 |
| `cubase insert load Vocal "CLA Vocals"` `cubase insert params Vocal 1` `cubase insert set Vocal 1 "Attack" 15` `cubase insert off Vocal 1` | 装插件 / 看参数 / 改参数 / 关插件 |
| `cubase plugins reverb` `cubase preset save Vocal 1 "我的预设"` | 搜插件 / 存预设 |

### 工程管理

| 命令 | 作用 |
|---|---|
| `cubase project` / `cubase project open D:\xxx.cpr` / `cubase project new 新歌` / `cubase project save` / `cubase project close --save` | 工程查看/开/建/存/关 |
| `cubase project check` / `cubase project report --mix` | 工程体检 / 写成 Markdown 交接 |
| `cubase ckpt save 修音前` `cubase ckpt list` `cubase ckpt restore 修音前` | 还原点（一步退回） |
| `cubase snap save 混音A` `cubase snap diff 混音A` `cubase snap restore 混音A --yes` | 混音快照（存/比/回） |

### 编曲（直接写进 Cubase）

| 命令 | 作用 |
|---|---|
| `cubase song --tempo 92 --sig 4/4 --sections Intro:4,Verse:8,Chorus:8 --tracks Piano:instrument:HALion,Bass,Drums:drum --reverb Vocal` | 一键起歌 |
| `cubase write Piano --chords "Fmaj7 Em7 | Dm7 G7" --style arp --bass "F1:4 C1:4" --drums "kick=x...,snare=..x."` | 和弦+贝斯+鼓型一次写进一轨 |
| `cubase write Melody --bar 1 --notes "C4:1 E4:1 G4:2" --new instrument --instrument HALion` | 写旋律 |
| `cubase drums Drums "kick=x...x...,snare=....x....,hat=x.x.x.x.x.x.x.x." --repeat 8` | 采样拼鼓 loop |
| `cubase fill Drums --at 8 --style snare --beats 1` / `cubase riser riser --at 8 --bars 2` | 过门 / 过渡音效 |
| `cubase chords write "C G Am F"` / `cubase chords read` / `cubase chords from-audio Guitar --write` | 和弦轨写/读/扒 |
| `cubase midiedit Vocal --from 1 --to 8 --quantize 1/16 --humanize-t 10 --transpose 2` | 改已有 MIDI |
| `cubase audio2midi Vocal --mode melody --quantize 1/8 --write-to Melody` | 音频转 MIDI |
| `cubase arrange insert --bar 8 --bars 4` / `cubase arrange copy --from 1 --to 8 --dest 17` / `cubase arrange marker --bar 9 --name Chorus` | 结构编辑 |
| `cubase modulate --from 9 --semitones 2` / `cubase tempomap --tempo 128 --sig 3/4` / `cubase follow Vocal --bpm 96` | 转调 / 速度轨 / 跟录音走 |
| `cubase harmony --per bar` / `cubase harmony-check --key C --parallels` | 和声分析 / 检查 |

### 混音

| 命令 | 作用 |
|---|---|
| `cubase mix` / `cubase mix check --reference ref.wav` | 混音体检 |
| `cubase mix gain --target -18 --measure rms --dry` | 增益分级 |
| `cubase mix balance --targets "{\"Kick\":-14,\"Bass\":-16,\"Vocal\":-13}"` | 按 LUFS 配平推子 |
| `cubase mix spread --width 90` / `cubase mix unmask --priority Vocal,Kick` / `cubase mix carve ref.wav --amount 70` | 声场 / 让频 / EQ 匹配参考 |
| `cubase mix tame Vocal Snare --max-cut 6` / `cubase mix compress Vocal --style vocal --gr 3` / `cubase mix ride Vocal --start 1 --end 8 --lufs -23` | 消共振 / 压缩 / 骑推子 |
| `cubase mix lows --keep-pct 70` / `cubase mix reverb --tracks Vocal,Piano` / `cubase mix delay Vocal --note 1/8.` | 低频清理 / 混响层次 / 对齐延迟 |
| `cubase mix phase KickIn --tracks KickOut,DI` / `cubase mix timing --grid 1/16` / `cubase mix mono` | 相位 / 对拍 / 单声道兼容 |
| `cubase mix name --overwrite` | 按内容自动命名（Audio 01→Kick） |

### 母带与交付

| 命令 | 作用 |
|---|---|
| `cubase master --lufs -14 --ceiling -1` | 按目标响度压限 |
| `cubase qc --file 母带.wav` | 交付 QC（格式/响度/真峰值） |
| `cubase export mixdown --name 混音v1 --start 1 --end 40` / `cubase export stems --tracks all` / `cubase export midi demo.mid` | 导出 |
| `cubase deliver --lufs -14 --stems` | 一键交付文件夹 |
| `cubase analyze demo.wav` / `cubase songmap ref.wav --chords` / `cubase compare ref.wav` | 响度分析 / 歌曲地图 / 编曲对比 |

### 技能（随时去 GitHub 找）

| 命令 | 作用 |
|---|---|
| `cubase skill list` | 全部技能（本机 cubase-ai 自带 13 个 + 拉下来的） |
| `cubase skill search 混音` | GitHub 搜技能（中文关键词自动转英文） |
| `cubase skill fetch owner/repo` | 拉仓库进 `skills\`（有 SKILL.md 就注册成技能） |
| `cubase skill show cubase-music` | 阅读技能（--all 全文） |
| `cubase skill run <名字>` | 技能自带 run.py/run.cmd 直接跑 |
| `cubase skill remove <名字> --yes` | 删除拉下来的技能 |

自己写技能：在 `skills\技能名\` 放 `SKILL.md`（可选 `run.py`），规范见 `skills\README.txt`。

### 直连全部 108 个工具

```powershell
cubase tools              # 列全部工具（绿=只读 黄=会改 红=删除）
cubase tools 混音         # 关键词过滤（支持中文：混音/鼓/母带/和弦…）
cubase tool cubase_set_transport action=play
cubase tool cubase_edit_midi track=Melody from_bar=1 transpose=3
cubase tool cubase_write_chords --json "{\"chords\":\"C G Am F\",\"bar\":1}"
cubase tool cubase_batch --json "[{\"tool\":\"cubase_set_transport\",\"args\":{\"action\":\"play\"}}]"
cubase tool cubase_get_meters --schema   # 看某个工具的完整参数
```

`key=value` 会自动转成 JSON（数字/布尔/数组都能识别）；`--dry` 只演练不落盘，`--yes` 确认破坏性操作，`--raw` 看原始 JSON。

### 交互模式

```powershell
cubase repl
cubase> mixer
cubase> write Piano --chords "C G Am F"
cubase> !dir D:\采样\   （! 开头执行系统命令）
cubase> exit
```

## 安全设计

- 每个工具带安全分级（绿/黄/红），`cubase tools` 里可见；红色（删除类）必须 `--yes`，CLI 会再拦一道。
- `--dry` 走 dry_run：只演练，不动工程（写 MIDI、混音、转调等大操作都支持）。
- 干活前 `cubase ckpt save <名字>` 存工程还原点，不满意 `cubase ckpt restore` 一步退回；混音用 `cubase snap save` 快照。
- 每个改动 bridge 都会从 Cubase 读回核对（`已从 Cubase 读回核对`）。

## 常见问题

**`MIDI port 'AIBRIDGE_TO_CUBASE' not found`**：loopMIDI 没开或端口没了。`cubase doctor` 看状态；打开 loopMIDI 即可恢复。

**端口翻倍（出现 `AIBRIDGE_FROM_CUBASE 8 / 10` 两个）**：系统里残留了一个重复的 MIDI 端点实例。管理员 PowerShell 跑一次，然后重开 loopMIDI：

```powershell
pnputil /remove-device "SWD\MIDISRV\MIDIU_KSA_2231017408357686856_002"
```

**`several MIDI ports match 'AIBRIDGE_FROM_CUBASE'`**：同上，端口重复了。

**脚本没应答（`The Cubase script did not answer`）**：Cubase 里 Studio → MIDI Remote Manager 启用 `CubaseAIBridge AIBridge`，或重载脚本。

**换 bridge 位置**：环境变量 `CUBASE_BRIDGE` 或 `cubase config set bridge D:\路径`。

**技能目录换位置**：环境变量 `CUBASE_SKILLS`。
