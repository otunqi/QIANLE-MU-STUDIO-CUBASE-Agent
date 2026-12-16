"""批量调用 cubase-ai-bridge 工具，一次进程内完成多个调用，减少往返。

用法:
    python run_multi.py <tool1> '<json1>' <tool2> '<json2>' ...
"""
import asyncio
import json
import sys
from pathlib import Path

BRIDGE = Path(r"C:\Users\Administrator\Doubao\cubase-ai\cubase-ai-bridge")
sys.path.insert(0, str(BRIDGE))

from cubase_ai_bridge.tools import handle_bridge_tool  # noqa: E402


def brief(out) -> str:
    text = "".join(o.text for o in out)
    try:
        data = json.loads(text)
    except Exception:
        return text
    return json.dumps({
        "tool": data.get("tool"),
        "ok": data.get("ok"),
        "verified": data.get("verified"),
        "observed": data.get("observed"),
        "not_verified_reason": data.get("not_verified_reason"),
        "error": data.get("error"),
    }, ensure_ascii=False, indent=2)


async def main() -> int:
    argv = sys.argv[1:]
    pairs = [(argv[i], json.loads(argv[i + 1]) if i + 1 < len(argv) else {})
             for i in range(0, len(argv), 2)]
    for name, args in pairs:
        print(f"\n===== {name} {json.dumps(args, ensure_ascii=False)} =====", file=sys.stderr)
        try:
            out = await handle_bridge_tool(name, args)
            print(brief(out))
        except Exception as exc:  # noqa: BLE001
            print(f"调用失败: {exc}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
