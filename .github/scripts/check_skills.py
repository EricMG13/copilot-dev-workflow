"""Validate .github/skills/*/SKILL.md frontmatter (stdlib only)."""

from __future__ import annotations

import sys
from pathlib import Path


def _unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def check_file(path: Path, folder: str) -> list[str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].strip() != "---":
        return ["missing opening --- frontmatter"]
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end is None:
        return ["frontmatter not closed by ---"]
    fm = lines[1:end]
    errors: list[str] = []

    name_line = next((ln for ln in fm if ln.startswith("name:")), None)
    if name_line is None:
        errors.append("missing name:")
    else:
        name = _unquote(name_line.split(":", 1)[1])
        if name != folder:
            errors.append(f"name {name!r} != folder {folder!r}")

    idx = next((i for i, ln in enumerate(fm) if ln.startswith("description:")), None)
    if idx is None:
        errors.append("missing description:")
    else:
        value = _unquote(fm[idx].split(":", 1)[1])
        if value in (">", "|") or value[:2] in (">-", "|-", ">+", "|+"):
            nxt = fm[idx + 1] if idx + 1 < len(fm) else ""
            if not (nxt[:1] in (" ", "\t") and nxt.strip()):
                errors.append("empty description block")
        elif not value:
            errors.append("empty description")
    return errors


def main() -> int:
    files = sorted(Path(".github/skills").glob("*/SKILL.md"))
    failures = 0
    for f in files:
        for reason in check_file(f, f.parent.name):
            print(f"{f}: {reason}")
            failures += 1
    if failures:
        return 1
    print(f"ok: {len(files)} skills")
    return 0


if __name__ == "__main__":
    sys.exit(main())
