# Cubase 16 MCP

在 Windows 上通过 MIDI Remote 将 Cubase 接到支持标准输入输出的 MCP 客户端。版本 3.0.0 提供 36 个工具，涵盖工程状态、播放、MIDI 实录、插件控制和回放试听。

[下载完整仓库 ZIP](https://github.com/Qinfeng-cell/cubase-mcp/archive/refs/heads/main.zip) · [单独下载 Codex Skill](https://github.com/Qinfeng-cell/cubase-mcp/raw/refs/heads/main/cubase16-mcp.zip) · [工具用法](TOOLS.md)

## 配套的 Codex Skill

`cubase16-mcp.zip` 包含独立的 `cubase16-mcp` 文件夹。它把流程分为回放与 MIDI 实录、音色和效果器、编曲与混音母带、制谱与交付四部分。仅播放时不录音。制谱从最终工程的 MIDI 核对弱起、移调、声部时值及总分谱，排练版单独校准入点。实际操作仍需要文中的 MCP、相应设备、音源及制谱工具。

1. 按下方步骤安装 MCP。在 PowerShell 中进入解压后的仓库根目录。已有同名 Skill 时先备份并核对版本。
2. 执行下面的命令安装 Skill 并只读查询接口。单独下载的用户可把 Skill ZIP 放在已有 MCP 的根目录执行。`mcp-root.local.txt` 只在本机记录可信安装目录，移动后请更新。也可用 `-McpRoot` 明确指定绝对路径。
3. 在新会话中用 `$cubase16-mcp 检查当前工程和选中轨，不做改动` 试运行。项目约定可参考 [AGENTS.example.md](AGENTS.example.md)，按实际路径合并。备用回录脚本是可选的本机工具，仓库内置回录用 `listen`。

```powershell
$skills = Join-Path $HOME '.codex\skills'
$skill = Join-Path $skills 'cubase16-mcp'
if (Test-Path -LiteralPath $skill) { throw '已存在同名 Skill，请先核对版本。' }
if (!(Test-Path -LiteralPath '.\CubaseMCP.exe')) { throw '请先构建并安装 MCP。' }
Expand-Archive -LiteralPath .\cubase16-mcp.zip -DestinationPath $skills
[IO.File]::WriteAllText((Join-Path $skill 'scripts\mcp-root.local.txt'), $PWD.Path)
& (Join-Path $skill 'scripts\Get-CubaseContext.ps1') -Schema status,listen
```

Skill ZIP 的 SHA-256 为 `023bf392751adac00ae286cac0a8622118558b121d1df598cbe36d209eda35b3`。

## MCP 组件

| 组件 | 用途 |
| --- | --- |
| `Server.cs` 与同目录 C# 文件 | 编译为本地 MCP 服务，处理 JSON-RPC、MIDI、音频回录及插件索引 |
| `Codex_StudioBridge.js` | 在 Cubase 中运行的 MIDI Remote 驱动，使用 StudioBridge 4 |
| `Invoke-Cubase.ps1` | 从 PowerShell 单独调用工具 |
| `Export-PluginList.ps1` | 按当前选中的乐器槽与插入槽生成本机插件清单 |
| [工具使用说明](TOOLS.md) | 查询参数、控制插件、试奏、实录以及回读 MIDI 的示例 |

## 环境

- Windows x64、Windows MIDI Services 和 Cubase 16。构建脚本使用 .NET Framework 自带的 64 位 C# 编译器。
- 推荐在 PowerShell 7 中运行脚本。测试使用 Node.js 18 或更高版本的内置模块。
- 回录相关功能指定 `Loopback (MOTU M Series)`，格式为 48 kHz、16 bit、立体声。其他声卡需要适配 `Motu.cs`。单纯读取工程状态、编辑插件参数和生成 MIDI 文件不需要该设备。

## 构建与测试

在可写的源码目录打开 PowerShell。先编译候选版本并跑测试。

```powershell
.\Build.ps1
node Test.cjs .\Candidate.exe
```

测试使用模拟宿主检查桥接逻辑，启动本地程序验证服务协议和工具参数，并在 `MIDI` 下生成测试音符文件。诊断会检查或创建专用 MIDI 端口。测试不向真实工程写入音符，真实音源加载、回录及输入路由仍需在 Cubase 中验证。

## 首次连接

1. 测试通过后，将候选程序复制为 `CubaseMCP.exe`，把桥接脚本放到个人文档中的 MIDI Remote 驱动目录。下面的首次安装命令遇到同名文件会停止。更新时先保存工作，退出宿主和调用端，备份旧程序与驱动，再成对更新。
2. 将程序的绝对路径配置为 MCP 客户端的标准输入输出命令。
3. 启动客户端使 MIDI 端口就绪，在 Cubase 的 MIDI Remote 管理器中重新加载脚本，确认 StudioBridge 的输入和输出都为 `Codex Bridge B`。

```powershell
$docs = [Environment]::GetFolderPath('MyDocuments')
$driver = Join-Path $docs 'Steinberg\Cubase\MIDI Remote\Driver Scripts\Local\Codex\StudioBridge'
$target = Join-Path $driver 'Codex_StudioBridge.js'
if ((Test-Path .\CubaseMCP.exe) -or (Test-Path -LiteralPath $target)) {
    throw '目标已存在，请先核对并备份现有版本。'
}
[void][IO.Directory]::CreateDirectory($driver)
[IO.File]::Copy((Resolve-Path .\Candidate.exe).Path, (Join-Path $PWD 'CubaseMCP.exe'), $false)
[IO.File]::Copy((Resolve-Path .\Codex_StudioBridge.js).Path, $target, $false)
(Resolve-Path .\CubaseMCP.exe).Path
```

Codex 可在用户的 `.codex/config.toml` 中配置下列条目。将示例路径换成上一步打印的路径。沿用历史连接名 `cubase14` 以兼容现有调用。如果已有该段，编辑原条目即可。

```toml
[mcp_servers.cubase14]
command = 'D:\Tools\cubase-mcp\CubaseMCP.exe'
```

在空白测试工程中检查连接。期望看到 `bridge=4`、`active=true`、`racks=17`。命令行也可以通过 `-Candidate` 指定候选程序。

```powershell
.\Invoke-Cubase.ps1 status
$s = .\Invoke-Cubase.ps1 project_snapshot
$s.channels | Format-Table slot,name,selected,armed,mute,solo
```

## 端口与录音

| 用途 | MCP 端 | Cubase 端 |
| --- | --- | --- |
| 状态、混音与插件控制 | Codex Bridge A | Codex Bridge B，专供 MIDI Remote |
| 发送演奏音符 | Codex Notes A | Codex Notes B，接目标乐器轨 |

首次演奏前可运行 `.\Invoke-Cubase.ps1 notes_port`。使用专用演奏输入，核对活动工程、唯一待录轨、隐藏轨、速度与空白区间。先用 preview 试奏，确认后再使用 record。工程快照只返回通道状态，不能据此判断某个区间有没有音符。回录可能包含其他系统声音。

## 本地数据

运行时生成的 `Catalog`、`Listen`、`MIDI` 与 `Presets` 均已加入忽略列表。首次使用预设检索时，请把下面的示例路径换成实际音色子目录。刷新操作会重建本机索引。

```powershell
.\Invoke-Cubase.ps1 instrument_catalog @{refresh=$true; roots=@('D:\Audio\Presets')}
.\Invoke-Cubase.ps1 preset_search @{extension='nki'; query='Harp'}
```

仓库不含音源、插件、音乐工程、录音或账号配置。仅在可信设备和可信 MCP 客户端上使用。服务通过本地标准输入输出通信，SysEx 请求编号用于匹配回复，不能提供身份认证。
