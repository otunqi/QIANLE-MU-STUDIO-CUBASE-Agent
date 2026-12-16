# QIANLE·MU STUDIO — Cubase AI 协作包（macOS 版）

> 作者：**钱乐@沐STUDIO**（山西长治 · 沐STUDIO 录音棚）
> 这是给 Mac 用户准备的可直接使用包：技能库（SKILL）+ 协作规范 + 混音学习库 + 给 AI 的开场白。

---

## 包里有什么

```
Mac版/
├── README-Mac使用说明.md      ← 你正在看的文件
├── 给AI的第一句话-Mac版.txt    ← 复制给 AI 的开场白（把 <路径> 换成你的实际路径）
├── 技能库/                    ← 4 个 AI 技能（纯文本 + 跨平台 Python）
│   ├── cubase-arrangement/    ← 编曲：写 MIDI、配器、CSS 弦乐用法（附 css_midi.py）
│   ├── tiechang-mixagent/     ← 贴唱混音：构建关系方法论 + 协作铁律
│   ├── vst-reverse-engineering/
│   └── douyin-laike-tuangou/
├── AI协作规范/
│   └── 贴唱混音方法论-构建关系.md
└── 混音学习库/
    ├── 00-索引.md
    └── 笔记/
```

---

## Mac 上怎么用（3 步）

### 第 1 步：装技能（给 AI 助手）

把 `技能库/` 里 4 个文件夹复制到你用的 AI 软件的 skills / 技能目录（豆包 Mac 版：设置里找到技能/工作区目录，把文件夹放进去）；
其他 AI（Claude、ChatGPT、Cursor 等）：直接把对应的 `SKILL.md` 拖进对话或放进它的 skills 目录让它读。

装好后新开对话，说"用 cubase-arrangement 技能帮我写弦乐"，或"用 tiechang-mixagent 技能开始贴唱混音"，AI 就会按里面的铁律和流程走。

### 第 2 步：开工

- **贴唱混音**：打开 `给AI的第一句话-Mac版.txt`，把里面的 `<Mac解压路径>` 换成你解压后的实际路径（例如 `/Users/你的用户名/Downloads/Mac版`），整段复制给 AI。
- **编曲写作**：直接说"用 cubase-arrangement 技能，在 XX 轨写 XX 小节前奏/弦乐"。

### 第 3 步（可选）：接上 Cubase 自动化

技能里的很多操作（写 MIDI、搬轨、读工程）走的是 **cubase-ai-bridge**（仓库里 `../CUBASE-Agent/CUBASE握手桥/` 里的 Python 源码，跨平台，Mac 上同样可以跑，需要有 Python 3.10+）：

1. 装 Python 3（`brew install python` 或官网安装包）
2. 在 `CUBASE握手桥/cubase-ai-bridge` 里建虚拟环境并装依赖：
   ```bash
   cd <解压路径>/../CUBASE-Agent/CUBASE握手桥/cubase-ai-bridge
   python3 -m venv .venv
   .venv/bin/pip install -r requirements.txt
   ```
3. Mac 上建两个虚拟 MIDI 端口（macOS 自带的 **音频 MIDI 设置** App → 窗口 → 显示 MIDI 工作室 → 新建两个虚拟端口）：`AIBRIDGE_TO_CUBASE`、`AIBRIDGE_FROM_CUBASE`
4. 把 `cubase-ai-bridge/midi_remote/` 里的 Cubase 驱动脚本装到 Cubase 的 MIDI Remote 管理器
5. 在技能文件里把 Windows 路径（`C:\Users\Administrator\Doubao\cubase-ai\...`）换成你的 Mac 路径即可

> 说明：仓库里的 `cb.cmd`、`.ps1` 脚本、`readme 里提到的 loopMIDI` 和 MixAgent 的 `.exe` 安装包都是 Windows 版，Mac 上用不了；
> MixAgent 插件的 Mac 版（VST3 / 安装包）需要单独编译，当前包里不含。贴唱混音的"听"这一半在 Mac 上可以先用耳朵 + Cubase 自带分析工具，或者你自己编译 MixAgent。

---

## 常用操作提示（Mac 路径示例）

| 用途 | Windows 写法 | Mac 写法 |
|---|---|---|
| 桥的 Python | `C:\...\cubase-ai-bridge\.venv\Scripts\python.exe` | `~/cubase-ai/cubase-ai-bridge/.venv/bin/python` |
| 技能目录 | `...\.doubao\agent_mode\workspace\.user_skills\` | 你所用 AI 软件的技能目录 |
| 音频工程 | `C:\Users\...\Desktop\...` | `/Users/你的名字/...` |

给 AI 前记得提醒一句："我用的是 Mac，路径请按 Mac 的来"。

---

## 持续学习（喂视频 / 文章）

- 混音类：把视频链接或文章丢给 AI，说"入库"——AI 会按 `混音学习库/00-索引.md` 的模板写笔记存到 `混音学习库/笔记/` 并在索引表登记一行，以后混音前先检索调用。
- 编曲类：说"把这个编曲教程学进 cubase-arrangement"，AI 会把音源用法（键位 / CC / 连奏延迟 / 限制）补进 `SKILL.md`。

---

## 版权

作者 / 维护：**钱乐@沐STUDIO**（沐STUDIO 录音棚）
供同行学习交流，转载请注明作者署名。完整仓库：https://github.com/otunqi/QIANLE-MU-STUDIO-CUBASE-Agent