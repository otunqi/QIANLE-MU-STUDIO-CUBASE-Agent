# 白盒分析（Ghidra）

## 无头导入与初步分析

```powershell
$env:JAVA_HOME='C:\Users\Administrator\Tools\jdk-25.0.5.1+2'
$gh='C:\Users\Administrator\Tools\ghidra_12.2_PUBLIC\support\analyzeHeadless.bat'
& $gh C:\Users\Administrator\Tools\ghidra_proj VSTProj -import "C:\path\to\Plugin.dll" -overwrite
```

导出：`-postScript ExportFunctions.java` 之类自带脚本需先写；更省事的做法是分析完直接用 GUI 打开
`C:\Users\Administrator\Tools\ghidra_12.2_PUBLIC\ghidraRun.bat`，在 CodeBrowser 里看。

## VST 插件在二进制里的锚点

1. **导出符号**：VST2 是 `VSTPluginMain` / `VstPluginMain`；VST3 是 `GetPluginFactory` + `bundleEntry`/`bundleExit`/`ModuleEntry`。从 `GetPluginFactory` 追下去能到 `IPluginFactory::createInstance`，再追到 `Processor::process`。
2. **参数注册**：VST3 走 `IEditController::getParameterInfo`；字符串常量里能搜到参数名、单位、`ParameterInfo` 的 flags。`probe_plugin.py` 列出的字符串是最快的入口索引。
3. **process 函数特征**：找引用 `ProcessData`（含 `numSamples`、`inputs`、`outputs`）的函数；进入后观察循环结构——
   - `for (i < numSamples)` 单样本循环 → IIR / 非线性 / 状态机
   - 先 FFT 再 `numSamples` 循环 → 频域处理（卷积混响、频谱类）
   - 成对出现 `upsample` / `downsample` 或 2×/4× 循环 → oversampling 失真类
4. **常量表**：`.rdata` 里连续排列的 float 数组多为滤波器系数、窗函数、波形整形曲线；用 capstone 或 Ghidra 的 Data Type Manager 按 float 解释导出。
5. **预设 chunk**：VST3 `IComponent::setState` 解析路径里能找到 chunk 结构（版本号 + 参数逐个读写），据此可写出兼容的预设读写器。

## 加壳判断

`probe_plugin.py` 输出里的 `packer` 字段已做签名比对（UPX / VMProtect / Themida / Enigma / ASPack / MPRESS / PECompact …）。
命中即说明 `.text` 段被加密或虚拟化，Ghidra 打开只能看到壳代码，此时**不要**试图脱壳，直接转黑盒测量。

未命中但段熵 > 7.2 且原始大小 > 64 KB，也要按可疑处理（可能是自定义加密或压缩资源）。

## 常用 Python 小工具

```python
import pefile, capstone
pe = pefile.PE(r"Plugin.dll")
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
sec = pe.sections[0]
code = sec.get_data()
for ins in md.disasm(code[:4096], sec.VirtualAddress):
    print(f"{ins.address:08x} {ins.mnemonic} {ins.op_str}")
```

字符串提取：`strings` 等价用
`python -c "import re,sys;d=open(sys.argv[1],'rb').read();print('\n'.join(m.decode('latin1') for m in re.findall(rb'[ -~]{6,}',d)))" Plugin.dll`

## 不该做的事

- 不修改原插件二进制，不注入、不打补丁。
- 不绕过授权/试用/序列号校验，即使找到了校验函数也停在"记录位置"这一步。
- 反编译出的代码只用于理解算法结构，重写时必须是自己的实现。
