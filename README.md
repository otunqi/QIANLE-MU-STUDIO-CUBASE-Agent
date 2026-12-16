# QIANLE·MU STUDIO — Cubase AI 协作工具包

> 作者：**钱乐@沐STUDIO**
> 一套让 AI 助手在 Cubase 里"听得到、改得动、写得出"的完整协作包：贴唱混音、编曲写作、VST 插件逆向、Cubase 自动化脚本，全部打包在这里。

---

## 目录

```
QIANLE-MU-STUDIO-CUBASE-Agent/
├── README.md                ← 你正在看的说明（总入口）
├── Mac版/                   ← macOS 用户直接可用的包（见下方"Mac 用户"）
├── dist/
│   └── QIANLE-MU-STUDIO-Mac版-技能包.zip   ← Mac 版打好的压缩包，发给朋友直接下
├── CUBASE-Agent/            ← 主工具包（混音/编曲/握手桥/CLI/学习库）
│   ├── AI协作规范/           ← 贴唱混音方法论总纲（构建关系）
│   ├── CUBASE握手桥/         ← cubase-ai-bridge：108 个 cubase_* 工具 + Cubase 端 MIDI Remote 驱动
│   ├── cubase_cli/           ← cubase 命令行（走带、混音台、写 MIDI、编曲、混音、母带、导出）
│   ├── tools/ + 工作区脚本/   ← 包络、平衡分析、频谱探测、截图/点击辅助脚本
│   ├── 混音学习库/            ← 结构化笔记库（喂视频/文章 → AI 提炼入库 → 混音前检索调用）
│   ├── 混音日志/              ← 实战记录与复盘
│   ├── 插件库.md              ← 本机插件扫描结果
│   ├── README-总说明.md       ← 新电脑从零安装 MixAgent + 握手桥 的详细步骤
│   └── 给AI的第一句话.txt      ← 贴唱混音开工时复制给 AI 的开场白模板
├── MixAgent/                ← 自研 VST3 监听插件全家桶（Windows 安装包 + 源码 + 守护进程）
│   ├── installer/MixAgent-Setup-Windows-1.0.0.exe  ← 新电脑双击装这个（挂推子后）
│   ├── plugin/              ← JUCE VST3 源码（Analyzer/Comms/PluginProcessor…）
│   ├── daemon/              ← 守护进程 + CLI（Python，纯标准库）
│   └── README.md            ← MixAgent 详细说明
├── 工具软件/loopMIDI/       ← loopMIDI.exe（第三方虚拟 MIDI 端口工具，作者 Tobias Erichsen）
└── 技能库/                   ← 给 AI 助手装的 SKILL（豆包 / 通用 SKILL.md 格式）
    ├── cubase-arrangement/      ← 编曲：写 MIDI、配器、CSS 弦乐用法、前奏案例
    ├── tiechang-mixagent/       ← 贴唱混音：构建关系方法论 + MixAgent 协作铁律
    ├── vst-reverse-engineering/ ← VST/VST3 插件逆向与复刻
```

---

## 一、这套东西能干什么

| 模块 | 作用 |
|---|---|
| **MixAgent（"听"）** | 自研 VST3 监听插件 + 守护进程，实时分析每条轨的电平 / 频谱 / 动态 / 人声特征，让 AI 能"听见"你混音台推子后的声音 |
| **cubase-ai-bridge（"写"）** | 握手桥 + Cubase 端 MIDI Remote 驱动 + 108 个 `cubase_*` 工具，直接读写工程：走带、混音台、插件参数、写 MIDI、自动化、导出 |
| **cubase CLI** | `cb.cmd` / `cubase.cmd` 一条命令调度以上能力，另带 `cx.py` 高层脚本（开工清单、事件音量、插件库扫描） |
| **AI 协作规范** | 贴唱混音方法论《构建关系》、编曲写作原则（先查音源说明书、和声跟已有声部走、表情靠 CC 等） |
| **技能库（SKILL）** | 让 AI 助手一开对话就"记得"整套流程与铁律，不用每次重贴长说明 |
| **学习库** | 你喂视频/文章，AI 精读提炼成结构化笔记入库，下次混音/编曲自动检索调用 |

---

## 二、Mac 用户（macOS 版）

Mac 用户不用装整套工具也能马上用：`Mac版/` 文件夹（或直接下载 `dist/QIANLE-MU-STUDIO-Mac版-技能包.zip`）里已备好跨平台的部分：

- `技能库/`（4 个 SKILL）、`AI协作规范/`、`混音学习库/`、`给AI的第一句话-Mac版.txt`、`README-Mac使用说明.md`
- 装技能：把 `技能库/` 里 4 个文件夹放进你所用 AI 软件的技能目录（其他 AI 直接发 `SKILL.md` 给它读）
- 开工：复制 `给AI的第一句话-Mac版.txt`，把 `<Mac解压路径>` 换成你的实际路径发给 AI
- 心跳桥的 Python 源码（`CUBASE-Agent/CUBASE握手桥/cubase-ai-bridge/`）是跨平台的，Mac 上用 macOS 自带的"音频 MIDI 设置"建虚拟端口即可，步骤见 `Mac版/README-Mac使用说明.md`

> 注意：`cb.cmd`、`.ps1` 脚本、loopMIDI 和 MixAgent 的 `.exe` 安装包是 Windows 版；MixAgent 的 Mac 版 VST3/安装包需要单独编译，当前包内不含。

---

## 三、新电脑从零到能用（Windows）

### 0. 环境要求

- **Cubase 15**（13 也行，15 优先）
- **Python 3.12**（MixAgent 守护进程和桥都用它）
- **Windows**（全套在 Windows 上开发验证）
- 需要 **loopMIDI**（建虚拟 MIDI 端口）和 **Kontakt / HALion / Omnisphere** 等常用音源

### 1. 装 MixAgent（"听"）和握手桥（"写"）

按 `CUBASE-Agent/README-总说明.md` 一步步来，所需文件都在本仓库里：

- MixAgent 安装：双击 `MixAgent/installer/MixAgent-Setup-Windows-1.0.0.exe`，装完重启 Cubase，在 Fx 里搜 `MixAgent`，每条轨都挂一个并放**推子后**
- loopMIDI：运行 `工具软件/loopMIDI/loopMIDI.exe`，新建两个虚拟端口 `AIBRIDGE_TO_CUBASE` / `AIBRIDGE_FROM_CUBASE`
- 建桥的 Python 环境（`CUBASE-Agent/CUBASE握手桥/cubase-ai-bridge/`）、装 Cubase 端 MIDI Remote 驱动
- 设置 `CUBASE_AI_PROJECTS`、验证 `cb.cmd cubase_bridge_status` → `"connected": true`

> loopMIDI 是第三方免费软件（作者 Tobias Erichsen，官网 https://www.tobias-erichsen.de/software/loopmidi.html），本仓库转发只为方便装；MixAgent 为钱乐@沐STUDIO 自研。

### 2. 装"技能库"给 AI 助手

以豆包桌面版为例，把 `技能库/` 下的四个文件夹整个复制到：

```
C:\Users\Administrator\AppData\Local\Doubao\User Data\Default\.doubao\agent_mode\workspace\.user_skills\
```

新开对话后，AI 就能识别 `cubase-arrangement`（编曲）、`tiechang-mixagent`（贴唱混音）等技能。
用其他 AI 工具的话，直接把对应 `SKILL.md` 发给它阅读即可。

### 3. 开工时对 AI 说什么

- **贴唱混音**：复制 `CUBASE-Agent/给AI的第一句话.txt` 里的内容（把路径换成你的实际路径），AI 会自检握手桥和 MixAgent，然后按"构建关系"四层流程开始。
- **编曲写作**：直接说"用 `cubase-arrangement` 技能，帮我在这轨写前奏/弦乐…"，AI 会先查音源说明书，再按标准流程写音符 + 表情自动化。
- **混音前必须被问的四件事**：歌曲风格、录音话筒型号、录音话放型号、参考歌曲。缺一个 AI 都会追问。

---

## 四、技能库清单（钱乐@沐STUDIO 定制）

| 技能 | 什么时候用 | 核心内容 |
|---|---|---|
| `cubase-arrangement` | 编曲、写前奏/弦乐/配器 | 写 MIDI 标准流程（导入 → 搬轨 → 回读核对 → 清临时轨）、写作原则、**CSS 弦乐速查**（键位、CC58、CC1 动态 / CC11 音量 / CC2 颤音、连奏延迟补偿）、前奏案例、`css_midi.py` 生成工具 |
| `tiechang-mixagent` | 贴唱 / 翻唱混音 | "构建关系"四层工作流、MixAgent 推子后监听、事件音量留余量、专门功能专用插件、参考曲用法、刺耳频段实测定位 |
| `vst-reverse-engineering` | 逆向 / 复刻 VST/VST3 插件 | 包分析、频响/失真/压缩曲线测量与重建 |

---

## 五、让 AI 持续学习（喂视频 / 文章）

### 混音类

1. 把视频或文章丢给 AI，说"入库"。
2. AI 按 `CUBASE-Agent/混音学习库/00-索引.md` 的模板提炼笔记（一句话核心 / 工作流 / 关键数值 / 反面清单 / 适用场景），存到 `混音学习库/笔记/YYYYMMDD-作者-主题.md` 并在索引表登记一行。
3. 下一首混音前，AI 先查索引按适用场景检索调用、举一反三。

### 编曲类

直接说"把这个编曲教程学进 `cubase-arrangement`"，AI 会把音源用法（键位 / CC / 连奏延迟 / 限制）和写作经验补进 `SKILL.md`。

### 更新技能

学习库里的思路和技能冲突或更好时，AI 会先和你商量，再更新 `技能库/<技能名>/SKILL.md`。

---

## 六、常用命令速查

```powershell
# 桥自检
CUBASE-Agent\cb.cmd cubase_bridge_status

# MixAgent 守护进程
cd CUBASE-Agent\MixAgent\daemon
mixagent.cmd start / status

# 开工清单（握手 + 读工程 + MixAgent 总览 + 自动存档）
python CUBASE-Agent\tools\cx.py startup

# 扫本机插件生成 插件库.md
python CUBASE-Agent\tools\cx.py scan-plugins
```

---

## 版权与致谢

- 作者 / 维护者：**钱乐@沐STUDIO**（山西长治 · 沐STUDIO 录音棚）
- 工具链：Cubase 15 + cubase-ai-bridge + MixAgent（自研 VST3）
- 方法论来源：《重新理解人声混音的出发点："构建关系"》（混音复仇者）及后续学习库入库内容
- 本仓库供同行学习交流，转载请保留作者署名 **钱乐@沐STUDIO**。