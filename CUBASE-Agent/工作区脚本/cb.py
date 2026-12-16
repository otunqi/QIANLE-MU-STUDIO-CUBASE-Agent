"""桥工具调用（JSON 走文件，避免 Windows 命令行引号转义问题）"""
import asyncio
import json
import os
import sys
from pathlib import Path

BRIDGE = Path(r"C:\Users\Administrator\Doubao\cubase-ai\cubase-ai-bridge")
sys.path.insert(0, str(BRIDGE))
from cubase_ai_bridge.tools import BRIDGE_TOOL_NAMES, handle_bridge_tool  # noqa: E402

os.environ.setdefault("CUBASE_AI_PROJECTS", r"C:\Users\Administrator\Desktop")


async def main() -> int:
    name = sys.argv[1]
    if name == "--search":
        key = sys.argv[2].lower()
        for n in sorted(BRIDGE_TOOL_NAMES):
            if key in n:
                print(" ", n)
        return 0
    if name == "--schema":
        from cubase_ai_bridge.tools import BRIDGE_TOOLS
        want = sys.argv[2:]
        for t in BRIDGE_TOOLS:
            if not want or t.name in want:
                print(f"### {t.name}")
                print(t.description)
                print(json.dumps(t.inputSchema, ensure_ascii=False, indent=2))
        return 0
    payload = "{}"
    if len(sys.argv) > 2:
        p = Path(sys.argv[2])
        payload = p.read_text(encoding="utf-8") if p.is_file() else sys.argv[2]
    args = json.loads(payload) if payload.strip() else {}
    out = await handle_bridge_tool(name, args)
    for item in out:
        text = getattr(item, "text", None)
        print(text if text is not None else item)
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))