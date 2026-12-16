# skills —— 技能目录

这里放从 GitHub 拉下来的技能（Doubao 的 SKILL.md 格式）。

常用操作：

    cubase skill search 混音          # 在 GitHub 上搜技能
    cubase skill fetch owner/repo     # 拉一个仓库下来（有 SKILL.md 的会注册成技能）
    cubase skill list                 # 看全部技能（含本机 cubase-ai 自带的）
    cubase skill show <名字>          # 阅读技能
    cubase skill run <名字>           # 技能自带 run.py / run.cmd 的话直接跑

技能结构（自己写也照这个来）：

    技能名/
      SKILL.md        # 技能说明：什么时候用、步骤、注意事项
      run.py          # 可选：可执行入口（会用 bridge venv 的 Python 运行）
      run.cmd         # 可选：可执行入口（Windows 批处理）

run.py 运行时能拿到这些环境变量：
  CUBASE_BRIDGE      cubase-ai-bridge 目录
  CUBASE_CLI_HOME    cubase CLI 所在目录（就是 CUBASE-Agent）
