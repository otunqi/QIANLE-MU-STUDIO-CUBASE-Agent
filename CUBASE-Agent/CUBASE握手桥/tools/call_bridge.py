"""直接调用 cubase-ai-bridge 的工具函数（绕过 MCP 客户端）。

用法:
    python call_bridge.py cubase_bridge_status
    python call_bridge.py cubase_read_arrangement {}
"""
import asyncio
import json
import sys
from pathlib import Path

BRIDGE = Path(r"C:\Users\Administrator\Doubao\cubase-ai\cubase-ai-bridge")
sys.path.insert(0, str(BRIDGE))

from cubase_ai_bridge.tools import BRIDGE_TOOL_NAMES, handle_bridge_tool  # noqa: E402


async def main() -> int:
    if len(sys.argv) < 2:
        print("可用工具（前 40 个）:")
        for n in sorted(BRIDGE_TOOL_NAMES)[:40]:
            print(" ", n)
        return 0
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
    args = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
    if name not in BRIDGE_TOOL_NAMES:
        print(f"没有这个工具: {name}")
        return 1
    out = await handle_bridge_tool(name, args)
    for item in out:
        text = getattr(item, "text", None)
        print(text if text is not None else item)
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
