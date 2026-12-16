"""Offline structural checks for the repository, not snippet or agent execution."""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")
LINK = re.compile(r"\]\(([^)\s]+)\)")
FENCE = re.compile(r"^\s{0,3}(`{3,}|~{3,})(.*)$")

def validate(root: Path) -> list[str]:
    errors = []
    skills = sorted(root.glob("skills/*/SKILL.md"))
    if not skills:
        errors.append("No discoverable skills")
    for path in skills:
        lines = path.read_text(encoding="utf-8").splitlines()
        if not lines or lines[0] != "---" or "---" not in lines[1:]:
            errors.append(f"{path}: missing frontmatter")
            continue
        end = lines.index("---", 1)
        meta = dict(line.split(": ", 1) for line in lines[1:end] if ": " in line)
        name = meta.get("name", "")
        desc = meta.get("description", "")
        if not NAME.fullmatch(name) or len(name) > 64 or name != path.parent.name:
            errors.append(f"{path}: invalid name")
        if not desc.strip() or len(desc) > 1024:
            errors.append(f"{path}: invalid description")
    for path in [root / "README.md", root / "AGENTS.md", *skills, *root.glob("docs/*.md"), *root.glob("evaluations/*.md"), *root.glob("frontend/*.md"), *root.glob("backend/*.md")]:
        if not path.is_file():
            errors.append(f"{path}: missing")
            continue
        fence = None
        for line in path.read_text(encoding="utf-8").splitlines():
            match = FENCE.match(line)
            if match:
                mark, rest = match.groups()
                if fence is None:
                    fence = mark
                elif mark[0] == fence[0] and len(mark) >= len(fence) and not rest.strip():
                    fence = None
                continue
            if fence:
                continue
            for dest in LINK.findall(line):
                if "://" in dest or dest.startswith(("#", "mailto:")):
                    continue
                target = (path.parent / dest.split("#", 1)[0]).resolve()
                if not target.is_relative_to(root.resolve()) or not target.exists():
                    errors.append(f"{path}: broken relative link {dest}")
        if fence:
            errors.append(f"{path}: unclosed fence")
    for domain in ("frontend", "backend"):
        index = root / domain / "index.md"
        if not index.is_file():
            errors.append(f"{index}: missing index")
            continue
        content = index.read_text(encoding="utf-8")
        for path in sorted(index.parent.glob("*.md")):
            if path != index and f"](./{path.name})" not in content:
                errors.append(f"{index}: missing {path.name}")
    return errors

if __name__ == "__main__":
    problems = validate(ROOT)
    for problem in problems:
        print(problem, file=sys.stderr)
    if not problems:
        print("Skill entry points, maintained local links and domain indexes: OK")
    sys.exit(bool(problems))
