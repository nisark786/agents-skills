"""Generate portable standalone skill directories from canonical sources."""
from pathlib import Path
import argparse
import re
import shutil

ROOT = Path(__file__).resolve().parents[1]

def package(root: Path, output: Path) -> None:
    output.mkdir(parents=True, exist_ok=False)
    for skill in sorted((root / "skills").glob("*/SKILL.md")):
        dest = output / skill.parent.name
        refs = dest / "references"
        refs.mkdir(parents=True)
        for folder in ("frontend", "backend", "docs", "evaluations", "skills", "examples"):
            source = root / folder
            if source.exists():
                shutil.copytree(source, refs / folder)
        for name in ("AGENTS.md", "README.md"):
            shutil.copy2(root / name, refs / name)
        content = skill.read_text(encoding="utf-8")
        content = re.sub(r'\]\(\.\./\.\./', '](references/', content)
        (dest / "SKILL.md").write_text(content, encoding="utf-8")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    package(ROOT, parser.parse_args().output)
