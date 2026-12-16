# Cubase 项目约定

操作 Cubase 16 或制谱时使用 `$cubase16-mcp`，按任务读对应章节。优先在当前工程验证，保护已有录音。仅播放用 `status`、`transport`，评价听感用 MOTU 实际回听。只在要求交付或检查离线渲染时导出音频。

本机 MCP 位于 `.\cubase-mcp`。旧会话实录及缺失工具用 `.\cubase-mcp\Invoke-Cubase.ps1`。独立回录备用 `.\work\motu-check.ps1`。若 Skill 不可用，先查该 MCP 的 README.md，核实活动工程、待录轨和目标区间再写入。
