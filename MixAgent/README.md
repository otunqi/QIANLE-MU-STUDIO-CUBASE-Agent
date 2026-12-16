# MixAgent v1.0

挂在 Cubase 每条轨**推子后**的 AI 分析代理插件：信号直通干声，插件把这条轨的
电平 / 频谱 / 动态 / 立体声 / 齿音指标经本地守护进程上报给代理；代理分析后通过
指令回写插件（当前期：Agent 增益、轨道标签；工程级写操作走既有 cubase CLI）。

```
 Cubase 轨道 ──▶ MixAgent 实例 ──▶ 17000 JSONL ──▶ mixagent_daemon ──▶ 代理(对话)
                     ▲                                  │ 17001 控制口
                     └────────── 指令回写 ─────────────┘
                                                      │
                                       工程级写操作（包络/EQ/压缩）
                                                      ▼
                                       既有 cubase CLI（loopMIDI ↔ bridge）
```

## 安装（推荐：用安装包）

双击 **`MixAgent-1.0.0-Setup.exe`**（需要管理员确认），装完：

| 内容 | 位置 |
|---|---|
| VST3 插件 | `C:\Program Files\Common Files\VST3\MixAgent.vst3` |
| Standalone 测试程序 | `C:\Program Files\MixAgent\MixAgent.exe` |
| 守护进程 + CLI | `C:\Program Files\MixAgent\daemon\` |
| 说明 | `C:\Program Files\MixAgent\README.md` |

开始菜单会建 `MixAgent` 组（MixAgent CLI / README / 卸载）。

**装完务必重启 Cubase**（或让其重扫插件），之后在 **Fx** 分类里能搜到 `MixAgent`。
卸载走「设置 → 应用」，会把 VST3 目录一并清干净。

守护进程需要 Python 3.12（本机已有）。没有 Python 也不影响插件出声，
只是 CLI / 代理那一侧连不上。

## 目录结构（源码）

```
MixAgent/
├── installer/                  安装包工程
│   ├── MixAgent.iss            Inno Setup 6 脚本
│   ├── MixAgent.ico            安装包与快捷方式图标
│   ├── payload/                打进去的文件
│   └── dist/                   产物：MixAgent-1.0.0-Setup.exe
├── plugin/                     JUCE VST3 + Standalone 工程
│   ├── CMakeLists.txt
│   ├── build.ps1               镜像到 ASCII 目录后编译（-Install 装入 VST3 目录）
│   └── Source/
│       ├── protocol.h          端口、频段定义与协议常量
│       ├── Analyzer.h/.cpp     后台 FFT 分析（实时线程只塞样本）
│       ├── Comms.h/.cpp        后台 TCP 线程，断线重连，收发 JSONL
│       ├── PluginProcessor.h/.cpp
│       └── PluginEditor.h/.cpp 连接状态 / 电平 / 频段条界面
├── daemon/
│   ├── mixagent_daemon.py       17000 插件口 + 17001 CLI 控制口（纯标准库）
│   ├── mixagent.py              CLI：status / metrics / send / ping
│   ├── mixagent.cmd             ASCII 启动器
│   └── registry.json            实例标签映射（运行后自动生成）
└── README.md
```

## 通信协议（JSONL，每行一个紧凑 JSON 对象，TCP 127.0.0.1）

### 插件 → daemon
| type    | 字段 |
|---------|------|
| hello   | instance, label, channels, sampleRate, plugin, version |
| metrics | instance, label, rmsDb, peakDb, crest, corr, deessDb, bands{sub,low,lowmid,mid,highmid,high} |
| ack     | instance, commandId, ok, detail |

### daemon → 插件（command）
| command    | payload          | 说明 |
|------------|------------------|------|
| set_gain   | value 0.00~1.50  | Agent Rider 增益（直通干声上的总增益） |
| set_label  | value 字符串     | 轨道标签，用于 CLI 按名寻址 |
| ping       | —                | 心跳 |

## 自己编译（开发用）

```powershell
cd C:\Users\Administrator\Desktop\Agent\MixAgent\plugin
.\build.ps1            # 产出 plugin\VST3\MixAgent.vst3
.\build.ps1 -Install   # 直接装入 C:\Program Files\Common Files\VST3\
```

打安装包（新产物要先放进 `installer\payload\`）：

```powershell
cd C:\Users\Administrator\Desktop\Agent\MixAgent\installer
& 'C:\Program Files (x86)\Inno Setup 6\ISCC.exe' MixAgent.iss
```

要求：VS2022 BuildTools、CMake 4.4.4、JUCE 9.0.7（本机 `C:\Users\Administrator\Tools`）。

## 日常使用

```cmd
:: 1. 起守护进程（可常驻）
mixagent.cmd start

:: 2. Cubase 里每条轨推子后挂一个 MixAgent

:: 3. 查看在线实例与实时指标
mixagent.cmd status
mixagent.cmd metrics 主唱

:: 4. 下发指令
mixagent.cmd send 主唱 set_gain 0.9
mixagent.cmd send 主唱 set_label 主唱
mixagent.cmd ping 主唱
```

## 已验证项（v1.0）

- JUCE 9.0.7 编译通过，VST3 / Standalone 双产物产出。
- Standalone 实例自动连 17000、上报 hello 与 metrics，CLI 可见在线状态与指标。
- `ping` / `set_gain` / `set_label` 指令往返均收到插件 ack。
- 实时音频线程只做样本入队，FFT 分析与 TCP 收发都在后台线程。

## 当前边界（v1.0）

- 实时音频线程零阻塞：分析在后台线程，插件内不跑模型。
- 代理拿到的是**特征指标**（离线可再喂音频片段），不是流式音频。
- 插件内只做总增益；画人声包络、挂 EQ / 压缩等工程级动作由代理经既有
  cubase CLI 完成，daemon 只做登记与中转。
- 轨道名在 VST3 里不易直接取到，默认用实例短号，可在 `set_label` 命名。

## 路线图

1. 人声包络 Rider：`cubase_ride_volume` 已在内置 bridge 里，接上即可用。
2. 链上分析 → 推荐/调用本机 EQ、压缩（FabFilter / UAD / Waves 等）。
3. 多轨联动：伴奏与人声比对，齿音 / 频段掩蔽告警。
4. 插件内参数化 EQ / 压缩 DSP 接线，支持代理直接回写曲线。
