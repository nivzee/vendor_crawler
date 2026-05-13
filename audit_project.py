from pathlib import Path

ROOT = Path(".").resolve()
OUT = ROOT / "project_audit.txt"

EXCLUDE_DIRS = {
    "venv", "__pycache__", ".git", ".pytest_cache",
    "node_modules", ".mypy_cache", ".ruff_cache"
}

INCLUDE_EXT = {".py"}

def should_skip(path: Path):
    return any(part in EXCLUDE_DIRS for part in path.parts)

def tree_lines(root: Path):
    lines = []
    for path in sorted(root.rglob("*")):
        if should_skip(path):
            continue
        rel = path.relative_to(root)
        depth = len(rel.parts) - 1
        prefix = "    " * depth + ("├── " if depth >= 0 else "")
        if path.is_dir():
            lines.append(f"{prefix}{path.name}/")
        else:
            lines.append(f"{prefix}{path.name}")
    return lines

def main():
    with OUT.open("w", encoding="utf-8") as f:
        f.write("# PROJECT AUDIT\n\n")
        f.write(f"ROOT: {ROOT}\n\n")

        f.write("## TREE\n\n")
        f.write("```text\n")
        f.write(".\n")
        for line in tree_lines(ROOT):
            f.write(line + "\n")
        f.write("```\n\n")

        f.write("## PYTHON FILE CONTENTS\n\n")

        py_files = [
            p for p in sorted(ROOT.rglob("*.py"))
            if not should_skip(p)
        ]

        for p in py_files:
            rel = p.relative_to(ROOT)
            f.write(f"\n\n### FILE: {rel}\n\n")
            f.write("```python\n")
            try:
                f.write(p.read_text(encoding="utf-8"))
            except UnicodeDecodeError:
                f.write(p.read_text(encoding="latin-1"))
            f.write("\n```\n")

    print(f"Saved audit to: {OUT}")
    print(f"Python files included: {len(py_files)}")

if __name__ == "__main__":
    main()
