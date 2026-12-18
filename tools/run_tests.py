"""Zero-dependency test runner and AST-based line coverage harness.

Runs stdlib unittest discovery inside trace.Trace so every executed line under
src/prometheus_alert_burn_auditor/ is counted against executable AST statements,
emitting junit.xml and coverage.json without external pytest/coverage plugins.
"""

from __future__ import annotations

import ast
import json
import os
import sys
import trace
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / "src"
PKG_DIR = SRC_DIR / "prometheus_alert_burn_auditor"
MIN_COVERAGE_PCT = 95.0


def _executable_lines(file_path: Path) -> set[int]:
    """Return line numbers of executable statements via AST, excluding docstrings."""
    source = file_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(file_path))
    raw_lines = source.splitlines()

    docstring_lines: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            if (
                node.body
                and isinstance(node.body[0], ast.Expr)
                and isinstance(node.body[0].value, ast.Constant)
                and isinstance(node.body[0].value.value, str)
            ):
                doc_node = node.body[0]
                end_ln = getattr(doc_node, "end_lineno", doc_node.lineno)
                for ln in range(doc_node.lineno, end_ln + 1):
                    docstring_lines.add(ln)

    skip_lines: set[int] = set()
    for idx, text in enumerate(raw_lines, start=1):
        stripped = text.strip()
        if "pragma: no cover" in stripped or stripped.startswith("if __name__"):
            skip_lines.add(idx)

    exec_lines: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.stmt) and hasattr(node, "lineno"):
            ln = node.lineno
            if ln in docstring_lines or ln in skip_lines:
                continue
            if isinstance(node, ast.If) and ln in skip_lines:
                continue
            # Exclude bare 'if __name__ == "__main__":' body lines.
            if (
                isinstance(node, ast.If)
                and isinstance(node.test, ast.Compare)
                and isinstance(node.test.left, ast.Name)
                and node.test.left.id == "__name__"
            ):
                end_ln = getattr(node, "end_lineno", ln)
                for sub_ln in range(ln, end_ln + 1):
                    skip_lines.add(sub_ln)
                continue
            exec_lines.add(ln)

    return exec_lines - skip_lines


def _write_junit(result: unittest.TestResult, total: int, path: Path) -> None:
    suite = ET.Element(
        "testsuite",
        attrib={
            "name": "prometheus-alert-burn-auditor",
            "tests": str(total),
            "failures": str(len(result.failures)),
            "errors": str(len(result.errors)),
            "skipped": str(len(result.skipped)),
        },
    )
    ET.ElementTree(suite).write(path, encoding="utf-8", xml_declaration=True)


def main() -> int:
    sys.path.insert(0, str(SRC_DIR))
    sys.path.insert(0, str(ROOT))

    # Clear pre-imported package modules so module-level definitions are traced.
    for mod_name in list(sys.modules):
        if mod_name == "prometheus_alert_burn_auditor" or mod_name.startswith(
            "prometheus_alert_burn_auditor."
        ):
            del sys.modules[mod_name]

    tracer = trace.Trace(count=True, trace=False)
    runner = unittest.TextTestRunner(verbosity=1)

    def _discover_and_run() -> unittest.TestResult:
        loader = unittest.TestLoader()
        suite = loader.discover(start_dir=str(ROOT / "tests"), pattern="test_*.py")
        return runner.run(suite)

    result = tracer.runfunc(_discover_and_run)
    counts = tracer.results().counts

    executed_by_file: dict[Path, set[int]] = {}
    for (filename, lineno), hit_count in counts.items():
        if hit_count > 0:
            resolved = Path(os.path.realpath(filename))
            executed_by_file.setdefault(resolved, set()).add(lineno)

    file_stats: dict[str, dict[str, object]] = {}
    total_exec = 0
    total_hit = 0
    for py_file in sorted(PKG_DIR.glob("*.py")):
        resolved = Path(os.path.realpath(py_file))
        exec_lines = _executable_lines(py_file)
        hits = executed_by_file.get(resolved, set()) & exec_lines
        missing = sorted(exec_lines - hits)
        total_exec += len(exec_lines)
        total_hit += len(hits)
        pct = round((len(hits) / len(exec_lines) * 100.0) if exec_lines else 100.0, 2)
        file_stats[str(py_file.relative_to(ROOT))] = {
            "executable_lines": len(exec_lines),
            "covered_lines": len(hits),
            "coverage_pct": pct,
            "missing_lines": missing,
        }

    overall_pct = round((total_hit / total_exec * 100.0) if total_exec else 100.0, 2)
    cov_payload = {
        "totals": {
            "executable_lines": total_exec,
            "covered_lines": total_hit,
            "percent_covered": overall_pct,
        },
        "files": file_stats,
    }
    (ROOT / "coverage.json").write_text(json.dumps(cov_payload, indent=2), encoding="utf-8")
    _write_junit(result, result.testsRun, ROOT / "junit.xml")

    print(
        f"\nTests run: {result.testsRun} | Failures: {len(result.failures)} | "
        f"Errors: {len(result.errors)} | Line coverage: {overall_pct:.2f}%"
    )

    if not result.wasSuccessful():
        return 1
    if overall_pct < MIN_COVERAGE_PCT:
        print(f"ERROR: Line coverage {overall_pct:.2f}% is below {MIN_COVERAGE_PCT:.1f}%")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
