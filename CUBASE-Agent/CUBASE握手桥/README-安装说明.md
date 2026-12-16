# Cubase AI 工具包 — 安装记录（2026-12-07）

安装位置：`C:\Users\Administrator\Doubao\cubase-ai\`
统一运行时：**Python 3.12.10**（本次新装，`C:\Users\Administrator\AppData\Local\Programs\Python\Python312`）

## 一、已装好并冒烟通过（3 个 MCP）

| 名称 | 工具数 | 状态 |
|---|---|---|
| `cubase-ai-bridge`（shaxiqaq） | 108 | ✅ 握手通过，MIDI Remote 驱动已装入 Cubase |
| `yoka-cubase-mcp`（yokadeeds-dev） | 64 | ✅ 握手通过，doctor 无错误 |
| `neocp`（sonakonadore / NeoCP） | 87 | ✅ 握手通过，MIDI Remote 驱动已装入 Cubase |

已写入 `C:\Users\Administrator\.codex\config.toml`（备份在同目录 `config.toml.bak-20261207-cubase`），Codex 重启后即可见。

## 二、已装为 Skill（4 个，SKILL.md 形式）

同一份同时放在两处：`C:\Users\Administrator\.agents\skills\` 和 `C:\Users\Administrator\.codex\skills\`

| Skill | 作用 |
|---|---|
| `cubase-music` | cubase-ai-bridge 的配套技能（写歌→编曲→混音→母带的操作手册） |
| `ki-studio-nicker` | yoka-cubase-mcp 的配套技能（混音/母带知识层 + 频率掩蔽建议） |
| `music-production` | 离线直接读写 .cpr 工程 + LilyPond 总谱，不操作界面 |
| `cubase-mentor` | 制作导师，靠 bounce 音频对比给反馈，不改工程 |

## 三、已下载但本机用不了（仅留源码备查）

| 仓库 | 原因 |
|---|---|
| `cubase-complete-mcp` | C#/.NET 8；本机无 .NET 8 Desktop Runtime。补装后可跑（有 Release zip） |
| `hedidjs-cubase-mcp` | 只支持 macOS（IAC Driver） |
| `cubase-mix-bot` | 只支持 macOS + Cubase 13 |
| `DAWLoop` | 是 VST3 创作插件，不是 Cubase 控制器 |

## 四、还差最后一步：建 MIDI 端口

loopMIDI 已在运行，但**端口必须手动建**（它没有命令行）。打开 loopMIDI，逐个添加下列名称，全部小写照抄：

- cubase-ai-bridge：`AIBRIDGE_TO_CUBASE`、`AIBRIDGE_FROM_CUBASE`
- yoka-cubase-mcp：`MACKIE_TO_CUBASE`、`MACKIE_FROM_CUBASE`、`AI_INPUT`
- neocp：`NeoCP to Cubase`、`NeoCP from Cubase`、`NeoCP Notes`

建完后：

1. 重启 Cubase（15 优先，13 也能跑）。
2. 打开一个工程，`工作室 → 工作室设置 → MIDI 端口设置`，把上面这些端口从 **All MIDI Inputs** 里去掉。
3. 重启 Codex，让它加载 3 个 MCP。
4. 先说一句「检查 Cubase 连接」之类的只读指令验证链路。

**提醒：三个服务器不要同时开**，它们各自要独占自己的 MIDI Remote 设备，同时启用容易互相抢端口、状态错乱。建议一次只开一个，按需要切换。

## 五、常用自检命令

```
# cubase-ai-bridge
C:\Users\Administrator\Doubao\cubase-ai\cubase-ai-bridge\.venv\Scripts\python.exe -m cubase_ai_bridge.generate --from-table --install
# yoka
cd C:\Users\Administrator\Doubao\cubase-ai\yoka-cubase-mcp
.venv\Scripts\python.exe -m runtime.setup.doctor
```

## 六、降级/卸载

- 移除 Codex 里的 MCP：删掉 `config.toml` 末尾「===== Cubase 控制类 MCP =====」之后的三段，或用备份覆盖回去。
- 移除 Cubase 驱动脚本：删除
  `Documents\Steinberg\Cubase\MIDI Remote\Driver Scripts\Local\cubaseaibridge\`
  和 `...\Local\NeoCP\`
- 整体卸载：删掉 `C:\Users\Administrator\Doubao\cubase-ai\` 与两个 skills 目录下的 4 个技能文件夹。
