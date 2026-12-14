"""Package canonical skills; copy only Markdown and explicitly supported examples."""
from pathlib import Path
import argparse
import re
import shutil

ROOT = Path(__file__).resolve().parents[1]

def package(root: Path, output: Path) -> None:
    root = root.resolve()
    output = output.resolve()
    for folder in ("frontend", "backend", "docs", "evaluations", "skills", "examples"):
        if output.is_relative_to(root / folder):
            raise ValueError("Output cannot be inside a source tree")
    output.mkdir(parents=True, exist_ok=False)
    for skill in sorted((root / "skills").glob("*/SKILL.md")):
        dest = output / skill.parent.name
        refs = dest / "references"
        refs.mkdir(parents=True)
        for folder in ("frontend", "backend", "docs", "evaluations", "skills"):
            for source in (root / folder).rglob("*.md"):
                if source.is_symlink():
                    raise ValueError("Symlinks are not supported")
                target = refs / source.relative_to(root)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
        # Copy example documentation only, not local credentials, environments or build output.
        for source in (root / "examples").glob("*/README.md"):
            target = refs / source.relative_to(root)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
        for name in ("AGENTS.md", "README.md"):
            shutil.copy2(root / name, refs / name)
        content = skill.read_text(encoding="utf-8")
        content = re.sub(r'\]\(\.\./\.\./', '](references/', content)
        (dest / "SKILL.md").write_text(content, encoding="utf-8")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    package(ROOT, parser.parse_args().output)
