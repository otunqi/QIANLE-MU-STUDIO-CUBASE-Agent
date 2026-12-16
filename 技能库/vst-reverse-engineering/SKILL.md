---
name: vst-reverse-engineering
description: 分析并重建 VST/VST3 音频插件。当用户给出 .vst3 包、.dll/.vst 模块，要求"看看这个插件是怎么做的""逆向一下""测一下它的频响/失真/压缩曲线""照着它重做一个""仿制/复刻某个效果器"时使用。覆盖静态体检（格式、位数、加壳、依赖库、导出符号）、Ghidra 无头反编译、pedalboard 黑盒测量（频响/延迟、THD、静态传输曲线、参数扫描），以及用 JUCE 重写为可编译的 VST3。
---

# VST 逆向与重建

## 环境（已装好，直接用绝对路径）

| 组件 | 路径 |
| --- | --- |
| CMake | `C:\Users\Administrator\Tools\cmake-4.4.4-windows-x86_64\bin\cmake.exe` |
| MSVC | VS 2022 BuildTools，`C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools` |
| JUCE 8 | `C:\Users\Administrator\Tools\sdks\JUCE`（已内置 VST3 SDK，无需子模块） |
| Ghidra 12.2 | `C:\Users\Administrator\Tools\ghidra_12.2_PUBLIC`，headless：`support\analyzeHeadless.bat` |
| JDK | Ghidra 用 `C:\Users\Administrator\Tools\jdk-25.0.5.1+2`（必须先设 `JAVA_HOME`） |
| Python | `C:\Users\Administrator\AppData\Local\Programs\Python\Python312\python.exe`（已装 pedalboard / pefile / capstone / numpy / scipy） |

GitHub 直连可能不通：取资源用代理前缀 `https://gh-proxy.com/` + 原始 GitHub URL；git 需加 `-c http.proxy= -c https.proxy=` 清掉本机失效代理。

## 工作流

1. **取证**：确认给的是 `.vst3` 包目录还是单个 `.dll/.vst`；问清效果器类型、能否在 DAW 里正常加载。原始文件只读，不复写不移动。
2. **静态体检**：`python scripts/probe_plugin.py <路径> --json out/probe.json`，读出格式（VST2/VST3）、架构、段熵、加壳特征、依赖库、导出符号。
3. **分流**：命中加壳（VMProtect/Themida/Enigma…）→ 放弃白盒，直接进第 4 步；未加壳 → 可先做白盒，见 `references/static-analysis.md`。
4. **黑盒测量**：`scripts/measure.py` 依次跑 `params` → `ir` → `thd` → `levels` → `sweep-param`，都带 `-o out/xxx`。判读规则见 `references/measurement-recipes.md`。
5. **建模**：把结果写成规格（滤波器阶数/截止/Q、失真类型与拐点、动态曲线、延迟），据此选 DSP 结构。
6. **重写**：复制 `assets/juce-plugin-template` 到项目目录，改 `CMakeLists.txt` 的工程名与 `PLUGIN_CODE`，再 `cmake -B build -G "Visual Studio 17 2022" -A x64`、`cmake --build build --config Release`。
7. **验收**：新旧插件跑同一套测量逐项对比；频响差 > ±0.5 dB、THD 差 > 6 dB、压缩拐点差 > 1 dB 就回第 5 步。

## 硬性规则

- 只做行为分析与原创重写。**不**破解授权校验、不脱壳商用保护、不搬运反编译出的机器码或受版权保护的资源（预设、采样、图形）。
- pedalboard 直接扫 `.vst3` 包目录会失败，必须先取 `Contents/x86_64-win/*.vst3`（脚本已内置）。
- 插件加载一次约 10–30 秒（Defender 实时扫描），同一脚本内复用实例，不要每步重开。
- MSVC 按 GBK 读源码，C++ 文件含中文注释必须加 `/utf-8`，否则报 C2447/C4819 假错误。
- 参数值域不要假设 0–1，从 `params` 输出的 `range` 取真实上下限；参数键名是内部 id（通常小写），不是显示名。
