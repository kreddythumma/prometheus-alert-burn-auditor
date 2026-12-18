"""Zero-dependency AST syntax and <= 100 character style linter."""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAX_LINE_LENGTH = 100
SCAN_DIRS = ("src", "tests", "experiments", "tools")


def check_file(path: Path) -> list[str]:
    """Validate Python syntax, line length <= 100 chars, and trailing spaces."""
    errors: list[str] = []
    source = path.read_text(encoding="utf-8")
    rel = path.relative_to(ROOT)

    try:
        ast.parse(source, filename=str(rel))
    except SyntaxError as exc:
        errors.append(f"{rel}:{exc.lineno}: SyntaxError: {exc.msg}")
        return errors

    for idx, line in enumerate(source.splitlines(), start=1):
        if len(line) > MAX_LINE_LENGTH:
            errors.append(
                f"{rel}:{idx}: line length {len(line)} exceeds {MAX_LINE_LENGTH}"
            )
        if line.rstrip(" \t") != line:
            errors.append(f"{rel}:{idx}: trailing whitespace")

    return errors


def main() -> int:
    violations: list[str] = []
    checked = 0
    for dirname in SCAN_DIRS:
        base = ROOT / dirname
        if not base.exists():
            continue
        for py_file in sorted(base.rglob("*.py")):
            checked += 1
            violations.extend(check_file(py_file))

    if violations:
        for item in violations:
            print(f"LINT FAIL: {item}")
        print(f"\nLint failed with {len(violations)} issue(s) across {checked} files.")
        return 1

    print(f"Lint passed: {checked} Python files clean (<= {MAX_LINE_LENGTH} chars).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
