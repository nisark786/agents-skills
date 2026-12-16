"""Generate selective standalone skills and a separate Antigravity always-on rule."""
from pathlib import Path
import argparse
import re

ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r"\]\(([^)\s]+)\)")
FENCE = re.compile(r"^\s{0,3}(`{3,}|~{3,})(.*)$")

def local_links(text):
    fence = None
    for line in text.splitlines():
        match = FENCE.match(line)
        if match:
            mark, rest = match.groups()
            if fence is None:
                fence = mark
            elif mark[0] == fence[0] and len(mark) >= len(fence) and not rest.strip():
                fence = None
            continue
        if not fence:
            yield from LINK.findall(line)

def local_target(root, source, link):
    if "://" in link or link.startswith(("#", "mailto:")):
        return None
    target = (source.parent / link.split("#", 1)[0]).resolve()
    if not target.is_relative_to(root):
        raise ValueError(f"Reference outside repository: {source}: {link}")
    return target

def package(root: Path, output: Path) -> None:
    root, output = root.resolve(), output.resolve()
    for folder in ("frontend", "backend", "docs", "evaluations", "skills", "examples"):
        if output.is_relative_to(root / folder):
            raise ValueError("Output cannot be inside a source tree")
    output.mkdir(parents=True, exist_ok=False)
    for entry in sorted((root / "skills").glob("*/SKILL.md")):
        dest = output / entry.parent.name
        refs = dest / "references"
        refs.mkdir(parents=True)
        # Traverse only the explicit Markdown dependency graph. Preserve linked
        # reference content but flatten names so primary links are one level deep.
        pending = [entry]
        mapping = {entry.resolve(): dest / "SKILL.md"}
        while pending:
            source = pending.pop()
            for link in local_links(source.read_text(encoding="utf-8")):
                target = local_target(root, source, link)
                if target is None or target.suffix.lower() != ".md":
                    continue
                if not target.is_file():
                    raise ValueError(f"Missing Markdown reference: {source}: {link}")
                if target not in mapping:
                    filename = "--".join(target.relative_to(root).parts)
                    mapping[target] = refs / filename
                    pending.append(target)
        for source, target in mapping.items():
            content = source.read_text(encoding="utf-8")
            links = set(local_links(content))
            def rewrite(match):
                link = match.group(1)
                if link not in links:
                    return match.group(0)
                referenced = local_target(root, source, link)
                if referenced not in mapping:
                    return match.group(0)
                import os
                relative = Path(os.path.relpath(mapping[referenced], target.parent)).as_posix()
                fragment = "#" + link.split("#", 1)[1] if "#" in link else ""
                return "](" + relative + fragment + ")"
            target.write_text(LINK.sub(rewrite, content), encoding="utf-8")

def stage_workspace(root: Path, output: Path) -> None:
    """Stage a shared workspace with a single root instruction file."""
    output = output.resolve()
    if output.exists():
        raise FileExistsError(output)
    package(root, output / ".agents" / "skills")
    (output / "AGENTS.md").write_bytes((root / "AGENTS.md").read_bytes())


def stage_antigravity(root: Path, output: Path) -> None:
    output = output.resolve()
    if output.exists():
        raise FileExistsError(output)
    agents = output / ".agents"
    package(root, agents / "skills")
    rules = agents / "rules"
    rules.mkdir()
    (rules / "principal-engineering.md").write_text(
        "---\ntrigger: always_on\n---\n\n" + (root / "AGENTS.md").read_text(encoding="utf-8"),
        encoding="utf-8",
    )

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    layouts = parser.add_mutually_exclusive_group()
    layouts.add_argument("--antigravity", action="store_true", help="Stage .agents/skills and always-on rule")
    layouts.add_argument("--workspace", action="store_true", help="Stage .agents/skills and root AGENTS.md")
    args = parser.parse_args()
    build = stage_antigravity if args.antigravity else stage_workspace if args.workspace else package
    build(ROOT, args.output)
