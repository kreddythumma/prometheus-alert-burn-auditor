"""Verify every anchored metric in docs/metrics.json directly against README.md.

Normalizes whitespace so short anchor phrases survive markdown line wrapping,
checks README.md directly (never concatenating CHANGELOG or ADRs), and confirms
every listed companion document exists on disk.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
METRICS_PATH = ROOT / "docs" / "metrics.json"


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def _format_candidates(pattern: str, value: object) -> list[str]:
    candidates = [pattern.format(value)]
    if isinstance(value, float) and value.is_integer():
        candidates.append(pattern.format(int(value)))
    return candidates


def verify_numbers() -> list[str]:
    """Return list of verification errors; empty list means all anchors match."""
    errors: list[str] = []
    if not METRICS_PATH.is_file():
        return [f"Missing metrics receipt file: {METRICS_PATH}"]

    payload = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
    metrics: dict[str, object] = payload.get("metrics", {})
    anchors: dict[str, list[str]] = payload.get("anchors", {})
    checked_docs: list[str] = payload.get("checked_documents", [])

    for doc_rel in checked_docs:
        doc_path = ROOT / doc_rel
        if not doc_path.is_file():
            errors.append(f"Missing required document listed in metrics.json: {doc_rel}")

    readme_path = ROOT / "README.md"
    if not readme_path.is_file():
        errors.append("Missing README.md")
        return errors

    readme_norm = _normalize(readme_path.read_text(encoding="utf-8"))

    for key, value in metrics.items():
        patterns = anchors.get(key)
        if not patterns:
            errors.append(f"Metric '{key}' has no anchor phrase defined in docs/metrics.json")
            continue
        matched = False
        rendered: list[str] = []
        for pat in patterns:
            for cand in _format_candidates(pat, value):
                rendered.append(cand)
                if cand in readme_norm:
                    matched = True
                    break
            if matched:
                break
        if not matched:
            errors.append(
                f"Metric '{key}'={value!r} not found in README.md via anchors {rendered}"
            )

    return errors


def main() -> int:
    errors = verify_numbers()
    if errors:
        for err in errors:
            print(f"RECEIPT FAIL: {err}")
        print(f"\nNumber check failed with {len(errors)} mismatch(es).")
        return 1

    payload = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
    count = len(payload.get("metrics", {}))
    print(f"Receipts verified: all {count} anchored metrics match README.md verbatim.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
