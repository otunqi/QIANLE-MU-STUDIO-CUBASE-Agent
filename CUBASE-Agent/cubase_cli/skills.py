"""技能子系统：本地技能管理 + 随时去 GitHub 找技能（SKILL.md 格式）。"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

from . import bridge, format as fmt

CLI_HOME = Path(__file__).resolve().parent.parent
SKILLS_DIR = Path(os.environ.get("CUBASE_SKILLS", CLI_HOME / "skills"))

# 本机已知技能源（cubase-ai 全家桶里已有的 SKILL.md）
BUILTIN_SCAN = [
    Path(r"C:\Users\Administrator\Doubao\cubase-ai\cubase-ai-bridge\skills"),
    Path(r"C:\Users\Administrator\Doubao\cubase-ai\cubase-mentor"),
    Path(r"C:\Users\Administrator\Doubao\cubase-ai\music-production"),
    Path(r"C:\Users\Administrator\Doubao\cubase-ai\yoka-cubase-mcp\skills"),
]

GITHUB_API = "https://api.github.com"


def _http_json(url: str) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": "cubase-cli", "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            sys.exit("GitHub API 限流（匿名搜索每分钟 10 次）。可运行 gh auth login 登录后重试，或稍等一分钟。")
        sys.exit(f"GitHub API 错误 HTTP {e.code}：{e.reason}")
    except urllib.error.URLError as e:
        sys.exit(f"连不上 GitHub：{e.reason}")


def _skill_dirs() -> list[tuple[str, Path, str]]:
    """[(名字, 目录, 来源)]：项目 skills 目录 + 本机已知技能。"""
    out: list[tuple[str, Path, str]] = []
    if SKILLS_DIR.is_dir():
        for sk in sorted(SKILLS_DIR.rglob("SKILL.md")):
            if ".tmp" in sk.parts:  # 拉取过程的临时目录
                continue
            name = sk.parent.name
            if any(n == name for n, _, _ in out):
                continue
            out.append((name, sk.parent, "项目"))
    for root in BUILTIN_SCAN:
        if not root.is_dir():
            continue
        for sk in sorted(root.rglob("SKILL.md")):
            name = sk.parent.name
            if any(n == name for n, _, _ in out):
                continue
            out.append((name, sk.parent, "本机"))
    return out


def _title(skill_dir: Path) -> str:
    md = skill_dir / "SKILL.md"
    if not md.is_file():
        return ""
    try:
        lines = md.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ""
    for line in lines:  # 优先 # 标题
        if line.strip().startswith("# "):
            return line.strip()[2:].strip()
    for line in lines:  # 退而求其次：front matter 之外第一行
        line = line.strip()
        if line and not line.startswith("---") and not line.startswith(("name:", "description:")):
            return line
    return ""


def _find(name: str) -> tuple[Path, str] | None:
    for n, d, src in _skill_dirs():
        if n == name:
            return d, src
    return None


def cmd_list() -> None:
    rows = []
    for name, d, src in _skill_dirs():
        rows.append([name, src, _title(d) or "(无标题)", str(d)])
    if not rows:
        print("还没有技能。试试 cubase skill search 混音 找 GitHub 上的技能，")
        print("再 cubase skill fetch 仓库名 拉下来。")
        return
    print(fmt.table(["技能", "来源", "简介", "位置"], rows))


def cmd_show(name: str, all_: bool = False) -> None:
    hit = _find(name)
    if not hit:
        sys.exit(f"没有这个技能：{name}（cubase skill list 看有哪些）")
    d, src = hit
    md = d / "SKILL.md"
    text = md.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    if not all_:
        print(fmt.bold(f"{name}（{src}）") + "  " + fmt.dim(f"共 {len(lines)} 行，--all 看全文"))
        print()
        lines = lines[:80]
    else:
        print(fmt.bold(f"{name}（{src}）"))
        print()
    print("\n".join(lines))


_ZH2EN = {
    "混音": "mixing", "母带": "mastering", "鼓": "drums", "贝斯": "bass", "和弦": "chords", "编曲": "arrangement",
    "技能": "skill", "插件": "plugin", "采样": "samples", "音频": "audio", "旋律": "melody", "音色": "sounds",
    "自动化": "automation", "吉他": "guitar", "钢琴": "piano", "合成器": "synthesizer", "人声": "vocal",
}


def _translate(query: str) -> str:
    words = []
    for zh, en in _ZH2EN.items():
        if zh in query:
            words.append(en)
    return " ".join(words) or query


def cmd_search(query: str, limit: int = 15) -> None:
    q = urllib.parse.quote(f"{_translate(query)} cubase")
    data = _http_json(f"{GITHUB_API}/search/repositories?q={q}&sort=stars&per_page={min(max(limit, 1), 30)}")
    items = data.get("items", [])
    if not items:
        print("GitHub 上没有匹配的仓库，换换关键词（比如 cubase skill 混音 / cubase midi remote）。")
        return
    rows = []
    for it in items:
        rows.append([it["full_name"], str(it.get("stargazers_count", 0)), it.get("description") or "", it["html_url"]])
    print(fmt.table(["仓库", "⭐", "简介", "链接"], rows))
    print()
    print(fmt.dim(f"拉取示例：cubase skill fetch {items[0]['full_name']}"))


def cmd_fetch(repo: str, branch: str = "main", force: bool = False) -> None:
    if "/" not in repo or len(repo.split("/")) != 2:
        sys.exit("仓库名要带所有者，如 owner/repo")
    name = repo.split("/")[1]
    target = SKILLS_DIR / name
    if target.exists():
        if not force:
            sys.exit(f"{target} 已存在。加 --force 覆盖，或 --branch 拉别的分支。")
        shutil.rmtree(target)
    url = f"{GITHUB_API}/repos/{repo}/zipball/{branch}"
    print(f"下载 {repo}（{branch}）…")
    req = urllib.request.Request(url, headers={"User-Agent": "cubase-cli"})
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            blob = r.read()
    except urllib.error.HTTPError as e:
        sys.exit(f"下载失败（HTTP {e.code}）：检查仓库名和分支名。")
    except urllib.error.URLError as e:
        sys.exit(f"连不上 GitHub：{e.reason}")
    SKILLS_DIR.mkdir(parents=True, exist_ok=True)
    tmp_zip = SKILLS_DIR / f".tmp_{name}.zip"
    tmp_unzip = SKILLS_DIR / ".tmp_unzip"
    tmp_zip.write_bytes(blob)
    try:
        with zipfile.ZipFile(tmp_zip) as z:
            tops = sorted({n.split("/")[0] for n in z.namelist() if n.split("/")[0]})
            if not tops:
                sys.exit("压缩包是空的。")
            z.extractall(tmp_unzip)
    except zipfile.BadZipFile:
        sys.exit("下载到的不是有效 zip。")
    finally:
        tmp_zip.unlink(missing_ok=True)
    src = tmp_unzip / tops[0] if len(tops) == 1 else tmp_unzip
    shutil.move(str(src), str(target))
    shutil.rmtree(tmp_unzip, ignore_errors=True)
    print(fmt.paint("green", "✓ 已装到") + f" {target}")
    skills = sorted(target.rglob("SKILL.md"))
    if skills:
        show_name = skills[0].parent.name
        for sk in skills[:5]:
            print("  • " + str(sk.relative_to(target)))
        t = _title(skills[0].parent)
        if t:
            print("  简介：" + t)
        print(fmt.dim(f"cubase skill show {show_name} 阅读；有 run.py/run.cmd 的话 cubase skill run {show_name} 直接跑。"))
    else:
        print(fmt.paint("yellow", "⚠ 仓库里没有 SKILL.md（标准技能格式）。") + " 已照常保存，可当资料库翻看。")


def cmd_remove(name: str, yes: bool = False) -> None:
    hit = _find(name)
    if not hit:
        sys.exit(f"没有这个技能：{name}")
    d, src = hit
    if src != "项目":
        sys.exit(f"{name} 是「{src}」自带的技能（{d}），不在项目 skills 目录里，管不了。")
    if not yes:
        sys.exit(f"要删 {d} 请加 --yes（目录会被整个删掉）。")
    shutil.rmtree(d)
    print(fmt.paint("green", "✓ 已删除") + f" {d}")


def cmd_run(name: str, args: list[str]) -> int:
    hit = _find(name)
    if not hit:
        sys.exit(f"没有这个技能：{name}")
    d, src = hit
    for entry in ("run.py", "run.cmd", "run.bat", "run.ps1"):
        p = d / entry
        if not p.is_file():
            continue
        env = os.environ.copy()
        env.setdefault("CUBASE_BRIDGE", str(bridge.bridge_root()))
        env.setdefault("CUBASE_CLI_HOME", str(CLI_HOME))
        print(fmt.dim(f"▶ {name}/{entry} " + " ".join(args)))
        if entry == "run.py":
            vpy = bridge.venv_python()
            if not vpy.is_file():
                sys.exit(f"bridge venv 缺失：{vpy}")
            return subprocess.run([str(vpy), str(p), *args], cwd=str(d), env=env).returncode
        return subprocess.run([str(p), *args], cwd=str(d), env=env, shell=True).returncode
    sys.exit(f"{name} 没有 run.py / run.cmd，不是可执行技能。它是知识技能：cubase skill show {name} 读一遍，按里面步骤来。")
    return 1
