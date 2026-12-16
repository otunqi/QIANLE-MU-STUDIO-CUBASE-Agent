> 作者 / 维护：**钱乐@沐STUDIO**（沐STUDIO 录音棚）

# AI 贴唱混音协作包（MixAgent + Cubase 握手桥）

> 这是一套让 AI 助手"听得到、改得动"Cubase 的工具包：
> **MixAgent** 负责"听"（实时分析每条轨的电平/频谱/动态/人声特征），
> **握手桥** 负责"写"（108 个工具直接读写 Cubase 工程）。
> 两者配合，AI 就能像坐在调音台旁的助理一样跟你对话着混音。

## 包内容

```
MixAgent插件+握手桥-<日期>.zip
├── README-总说明.md          ← 你正在看的文件
├── 给AI的第一句话.txt         ← 复制给 AI 的开场白（替换路径后直接用）
├── AI协作规范\               ← AI 的"大脑"（自成一体，任何账号可用）
│   └── 贴唱混音方法论-构建关系.md
├── MixAgent\                 ← "听"的通道（AI 自研 VST3 插件全家桶）
│   ├── installer\dist\MixAgent-1.0.0-Setup.exe   ← 新电脑装这个
│   ├── plugin\               ← JUCE C++ 源码（想改功能看这里）
│   ├── daemon\               ← 守护进程 + CLI（Python，纯标准库）
│   └── README.md             ← 插件详细说明（协议/编译/用法）
└── CUBASE握手桥\             ← "写"的通道（cubase-ai-bridge）
    ├── cubase-ai-bridge\     ← 桥源码（108 个 cubase_* 工具 + Cubase 端 MIDI Remote 驱动）
    ├── tools\call_bridge.py  ← 命令行直调器
    ├── cx.py                 ← AI 高层控制脚本（开工清单/事件音量/日志/插件库扫描）
    ├── cb.cmd                ← 快捷入口
    ├── README-安装说明.md    ← 原始安装记录
    └── 迁移说明-新电脑必读.md ← 桥的安装步骤与踩坑记录
```

## 新电脑从零到能用的完整步骤

### 第 0 步：环境要求

- **Cubase 15**（13 也行，15 优先）
- **Python 3.12**（MixAgent 守护进程和桥都用它）
- **Windows**（全套都在 Windows 上开发验证）

### 第 1 步：装 MixAgent（"听"）

1. 双击 `MixAgent\installer\dist\MixAgent-1.0.0-Setup.exe`（管理员确认）；
2. 装完**重启 Cubase**，在插件 Fx 分类里搜 `MixAgent`；
3. **把要监听的每条轨都挂一个 MixAgent，挂推子后**（约定：统一 post-fader）；
4. 启动守护进程：
   ```cmd
   cd MixAgent\daemon
   mixagent.cmd start
   mixagent.cmd status     ← 看到实例 ONLINE 且播放时有电平，"听"就通了
   ```

### 第 2 步：装握手桥（"写"）

1. 装 loopMIDI 并运行，**手动创建两个虚拟端口**（名字一字不差）：
   - `AIBRIDGE_TO_CUBASE`
   - `AIBRIDGE_FROM_CUBASE`
2. 建桥运行环境：
   ```powershell
   cd CUBASE握手桥\cubase-ai-bridge
   python -m venv .venv
   .venv\Scripts\pip install -r requirements.txt
   ```
3. 装 Cubase 端驱动：把 `cubase-ai-bridge\midi_remote\` 里的脚本复制到
   `文档\Steinberg\Cubase\MIDI Remote\Driver Scripts\Local\cubaseaibridge\`，重启 Cubase；
4. Cubase「工作室 → 工作室设置 → MIDI 端口设置」把两个 AIBRIDGE 端口从 All MIDI Inputs 里去掉；
5. 告诉桥你的工程放在哪（它默认只在 `文档\Cubase Projects` 找 .cpr）：
   ```powershell
   setx CUBASE_AI_PROJECTS "你的工程所在文件夹"
   ```
6. 验证：
   ```powershell
   cd CUBASE握手桥
   .\cb.cmd cubase_bridge_status      ← "connected": true 就通了
   ```

### 第 3 步：跑通 AI 高层脚本 cx.py

```powershell
python cx.py startup          ← 开工清单：握手+读工程+MixAgent总览+自动存档
python cx.py scan-plugins     ← 扫本机插件生成 插件库.md
python cx.py event-volume 轨名 -10    ← 例：给某轨事件音量降 10dB
```
（cx.py 里写死的路径可用环境变量 CX_BRIDGE / CX_CALLER / CX_MIXAGENT / CX_WORKDIR 覆盖）

## 给 AI 助手的使用说明（重要——适用于任何电脑、任何 AI 账号）

AI 助手的记忆和技能不跟包走，所以包内自带了"大脑"，任何干净的 AI 账号都能上岗：

1. **第一步永远是让 AI 读书**：把 `给AI的第一句话.txt` 内容复制给 AI（替换其中的
   `<解压路径>` 为实际路径）。它会依次读 `README-总说明.md` 和
   `AI协作规范\贴唱混音方法论-构建关系.md`，然后自动自检链路。
2. `AI协作规范\贴唱混音方法论-构建关系.md` 是**自成一体**的协作总纲（四层工作流、
   铁律、数值目标卡、回退协议、MixAgent 数据用法、持续学习接口），AI 读完即可
   按同一套方法论干活，不依赖任何账号记忆。
3. 如果你的 AI 支持自定义技能（SKILL），可额外把
   `AI协作规范\贴唱混音方法论-构建关系.md` 注册为技能长期生效。
4. 用户侧要做的只有三件事：解压 → 按上面步骤装好两条链路 → 复制开场白给 AI。

## 常见问题

| 症状 | 处理 |
|---|---|
| `cb.cmd` 报 JSON 错误 | cmd 层会剥引号，改用 python 直接调 `tools\call_bridge.py`，JSON 用单引号包 |
| 桥报 "cannot tell where xxx.cpr is" | 设好 `CUBASE_AI_PROJECTS`（见第 2 步第 5 小步） |
| MixAgent 实例不在线 | 检查 daemon 是否启动（`mixagent.cmd start`）、Cubase 是否播放中 |
| 多个 MIDI Remote 抢端口 | 一次只启用一个（cubase-ai-bridge / NeoCP 等不要同时开） |
| 读工程很慢/超时 | DAWproject 全量导出本来就重（音频大时 10–90s），也可能是 Cubase 有弹窗待处理 |

## 已验证环境

Windows 11 + Cubase 15.0.40 + Python 3.12.10 + loopMIDI，MixAgent v2.0（JUCE 9.0.7）。
