# MixAgent 二期开发 backlog

> 混音过程中发现痛点随手记进来，攒够一批一起改（plugin 源码在 `C:\Users\Administrator\Desktop\Agent\MixAgent\plugin\`）。

## 来自 README 路线图（v1.0）

1. [ ] 人声包络 Rider：接 `cubase_ride_volume`，自动画逐句音量自动化。
2. [ ] 链上分析 → 推荐并调用本机 EQ / 压缩（FabFilter / UAD / Waves）。
3. [ ] 多轨联动：伴奏与人声实时比对，齿音 / 频段掩蔽实时告警（当前 balance 是被动查询）。
4. [ ] 插件内参数化 EQ / 压缩 DSP 接线，支持代理直接回写曲线。

## 2026-12-15 贴唱实战中发现

5. [ ] `report` 的 LUFS-I/LRA 是从实例创建起累计的：希望支持"按时间段测量"（start/stop/reset 更顺手）。
6. [ ] `status` 里旧会话残留实例（off 状态）与在线实例混在一起：希望自动清理超过 N 小时无心跳的登记项。
7. [ ] 认轨依赖频谱特征猜：希望插件能在 Cubase 里读到宿主轨道名（VST3 host 回调），hello 直接带 track name。
8. [ ] `ab snapshot/diff` 目前是单实例：希望支持"整体快照"（一次存两轨），diff 出关系层面的变化。
