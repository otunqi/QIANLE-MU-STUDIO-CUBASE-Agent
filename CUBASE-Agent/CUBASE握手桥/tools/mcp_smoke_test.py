import json, subprocess, sys, threading, time

TARGETS = [
    ("cubase_ai_bridge", r"C:\Users\Administrator\Doubao\cubase-ai\cubase-ai-bridge\.venv\Scripts\python.exe",
     [r"C:\Users\Administrator\Doubao\cubase-ai\cubase-ai-bridge\run_server.py"],
     r"C:\Users\Administrator\Doubao\cubase-ai\cubase-ai-bridge"),
    ("yoka_cubase_mcp", r"C:\Users\Administrator\Doubao\cubase-ai\yoka-cubase-mcp\.venv\Scripts\python.exe",
     ["-m", "runtime.mcp.server"],
     r"C:\Users\Administrator\Doubao\cubase-ai\yoka-cubase-mcp"),
    ("neocp", r"C:\Users\Administrator\Doubao\cubase-ai\sonakonadore-cubase-mcp\.venv\Scripts\python.exe",
     ["-m", "neocp.server"],
     r"C:\Users\Administrator\Doubao\cubase-ai\sonakonadore-cubase-mcp"),
]

init = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2024-11-05", "capabilities": {},
                   "clientInfo": {"name": "smoke", "version": "1.0"}}}
listreq = {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}

for name, exe, args, cwd in TARGETS:
    print(f"===== {name} =====", flush=True)
    try:
        p = subprocess.Popen([exe] + args, cwd=cwd, stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             text=True, encoding="utf-8", errors="replace")
    except Exception as e:
        print("  启动失败:", e, flush=True)
        continue
    out = []
    def reader():
        for line in p.stdout:
            out.append(line.rstrip())
    t = threading.Thread(target=reader, daemon=True)
    t.start()
    try:
        p.stdin.write(json.dumps(init) + "\n")
        p.stdin.flush()
        time.sleep(4)
        p.stdin.write(json.dumps(listreq) + "\n")
        p.stdin.flush()
        time.sleep(5)
    except Exception as e:
        print("  写入失败:", e, flush=True)
    p.terminate()
    try:
        p.wait(timeout=8)
    except Exception:
        p.kill()
    err = p.stderr.read() if p.stderr else ""
    got = False
    for line in out:
        if not line.startswith("{"):
            continue
        try:
            obj = json.loads(line)
        except Exception:
            continue
        if obj.get("id") == 1:
            si = obj.get("result", {}).get("serverInfo", {})
            print(f"  initialize OK -> {si.get('name')} {si.get('version')} | protocol {obj.get('result',{}).get('protocolVersion')}", flush=True)
            got = True
        elif obj.get("id") == 2:
            tools = obj.get("result", {}).get("tools", [])
            print(f"  tools/list -> {len(tools)} 个工具", flush=True)
            got = True
    if not got:
        print("  无有效响应", flush=True)
        if out:
            print("  stdout:", " | ".join(out[:3])[:400], flush=True)
        if err:
            print("  stderr:", err.strip()[-400:], flush=True)
