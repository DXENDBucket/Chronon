"""Read-only handoff and local reference check. Does not run experiments."""
import argparse
import re
import sys
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
CURRENT = "docs/current.md"
ENTRY_POINTS = ("README.md", "AGENTS.md", CURRENT, "docs/research.md", "experiments/TEMPLATE.md")
SECTIONS = ("最新证据", "当前决定", "下一个问题", "改向条件")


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


def main():
    if not sys.stdout.isatty():
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="only show check status")
    args = parser.parse_args()
    latest, current, errors = inspect(ROOT)
    if not args.check:
        print(current)
    if errors:
        for error in errors:
            print(f"[!] {error}")
        return 1
    print(f"交接入口检查通过 · {latest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
