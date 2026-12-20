"""Check the local handoff and print or copy the current goal. Does not run experiments."""
import argparse
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
CURRENT = "docs/current.md"
ROADMAP = "docs/roadmap.md"
ENTRY_POINTS = ("README.md", "AGENTS.md", CURRENT, "docs/research.md", "experiments/TEMPLATE.md")
SECTIONS = ("最新证据", "当前决定", "下一个问题", "改向条件")


def goal_text(root):
    """Extract only the newest stage. Never fall back to a complete but older goal."""
    path = root/ROADMAP
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    parts = re.split(r"(?m)^## ", text, maxsplit=2)
    stage = parts[1] if len(parts)>1 else ""
    match = re.search(r"(?ms)^### 可复制目标[ \t]*\n+(?:[^#`\n][^\n]*\n+)*"
                      r"^```text[ \t]*\n(.*?)^```[ \t]*$", stage)
    if not match or not match[1].strip():
        raise ValueError(f"{ROADMAP} 最新阶段缺少「可复制目标」的完整 text 代码块")
    return match[1].strip("\n")


def copy_goal(text):
    """Bypass the calling shell's native output decoder. Never put the goal in argv."""
    if sys.platform != "win32":
        raise OSError("--copy-goal requires Windows. Use --goal to print the text.")
    shell = Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
    script = """
$ErrorActionPreference = 'Stop'
$reader = [IO.StreamReader]::new([Console]::OpenStandardInput(), [Text.UTF8Encoding]::new($false, $true))
$goal = $reader.ReadToEnd()
if ([string]::IsNullOrWhiteSpace($goal)) { throw 'Empty goal' }
Add-Type -AssemblyName System.Windows.Forms
[Windows.Forms.Clipboard]::SetText($goal)
if (-not [string]::Equals([Windows.Forms.Clipboard]::GetText(), $goal, [StringComparison]::Ordinal)) {
    throw 'Clipboard verification failed'
}
"""
    subprocess.run([shell, "-NoProfile", "-NonInteractive", "-STA", "-Command", script],
                   input=text.encode("utf-8"), check=True)


def prose(text):
    text = re.sub(r"(?ms)^```.*?^```[ \t]*$", "", text)
    return re.sub(r"`[^`\n]*`", "", text)


def links(root, page, text, errors):
    """Inline Markdown links in entry documents, excluding web URLs and anchors."""
    targets = set()
    for ref in re.findall(r"\[[^]\n]*\]\(([^)\n]+)\)", text):
        if re.match(r"^[a-zA-Z][\w+.-]*:|^//", ref):
            continue
        path = unquote(ref.split("#")[0].split("?")[0])
        if not path:
            continue
        target = ((root/page).parent/path).resolve()
        if not target.is_relative_to(root) or not target.exists():
            errors.append(f"{page} 链接失效或超出仓库 {ref}")
        else:
            targets.add(target.relative_to(root).as_posix())
    return targets


def inspect(root):
    root = root.resolve()
    errors, documents, refs = [], {}, {}
    for page in ENTRY_POINTS:
        path = root/page
        if not path.is_file():
            errors.append(f"缺少 {page}")
        documents[page] = path.read_text(encoding="utf-8") if path.is_file() else ""
        refs[page] = links(root, page, prose(documents[page]), errors)

    current = documents[CURRENT]
    try:
        goal_text(root)
    except ValueError as exc:
        errors.append(str(exc))
    sections = re.findall(r"(?ms)^## ([^\n]+)\n(.*?)(?=^## |\Z)", current)
    for title in SECTIONS:
        parts = [body.strip() for name, body in sections if name == title]
        if len(parts) != 1 or not parts[0]:
            errors.append(f"{CURRENT} 需要一处非空的「{title}」")
    for page in ("README.md", "AGENTS.md"):
        if CURRENT not in refs[page]:
            errors.append(f"{page} 未指向 {CURRENT}")

    reports = sorted((p for p in (root/"experiments").glob("*/README.md")
                      if p.parent.name.isdecimal()), key=lambda p: int(p.parent.name))
    latest = reports[-1].relative_to(root).as_posix() if reports else None
    if latest is None:
        errors.append("未找到编号实验报告")
    else:
        evidence = dict(sections).get(SECTIONS[0], "")
        if latest not in links(root, CURRENT, prose(evidence), []):
            errors.append(f"{CURRENT} 最新证据未指向 {latest}")
        if latest not in refs["README.md"]:
            errors.append(f"README.md 未收录 {latest}")

    def libraries(targets):
        return {p for p in targets if p.startswith("dist/") and p.endswith(".jar")}

    decision = dict(sections).get(SECTIONS[1], "")
    if libraries(refs["README.md"]) != libraries(links(root, CURRENT, prose(decision), [])):
        errors.append(f"README.md 与 {CURRENT} 当前决定的 dist 库链接不一致")
    return latest, current, errors


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="only show check status")
    mode.add_argument("--goal", action="store_true", help="print the current roadmap goal verbatim")
    mode.add_argument("--copy-goal", action="store_true", help="copy the verified goal to the Windows clipboard")
    args = parser.parse_args(argv)
    latest, current, errors = inspect(ROOT)
    if not args.check and not args.goal and not args.copy_goal:
        print(current)
    if errors:
        for error in errors:
            print(f"[!] {error}", file=sys.stderr if args.goal or args.copy_goal else sys.stdout)
        return 1
    if args.copy_goal:
        text = goal_text(ROOT)
        try:
            copy_goal(text)
        except OSError as exc:
            print(f"[!] {exc}", file=sys.stderr)
            return 1
        except subprocess.CalledProcessError:
            print("[!] Could not copy and verify the goal.", file=sys.stderr)
            return 1
        print(f"Goal copied and verified ({len(text)} characters).")
        return 0
    if args.goal:
        print(goal_text(ROOT))
        return 0
    print(f"交接入口检查通过 · {latest}")
    return 0


if __name__ == "__main__":
    if not sys.stdout.isatty():
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
