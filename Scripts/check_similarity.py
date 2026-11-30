#!/usr/bin/env python3
"""Detect exact-normalized, near-duplicate, and template-variant corpus text."""

from __future__ import annotations

import argparse
import difflib
import re
from collections import defaultdict
from pathlib import Path

from content_common import iter_text_fields, load_corpus, normalized_text

DIGITS = re.compile(r"\d+")


def check(root: Path, threshold: float) -> list[str]:
    articles, objective, translation = load_corpus(root)
    checked_suffixes = (".prompt", ".passage", ".korean", ".chinese", ".sourceText", ".referenceTranslation")
    all_fields = [
        (location, text, normalized_text(text))
        for location, text in iter_text_fields([articles, *objective, *translation])
        if location.endswith(checked_suffixes)
    ]
    # A reading-comprehension passage is intentionally repeated on each question in
    # its group. Treat that storage convention as one text unit.
    deduplicated_fields = []
    seen_passages = set()
    for field in all_fields:
        if field[0].endswith(".passage") and field[2] in seen_passages:
            continue
        if field[0].endswith(".passage"):
            seen_passages.add(field[2])
        deduplicated_fields.append(field)
    exact_fields = [field for field in deduplicated_fields if len(field[2]) >= 4]
    fields = [field for field in deduplicated_fields if len(field[2]) >= 12]
    findings = []
    exact = defaultdict(list)
    templates = defaultdict(list)
    for location, text, normalized in exact_fields:
        exact[normalized].append(location)
    for location, text, normalized in fields:
        templates[DIGITS.sub("#", normalized)].append(location)
    for locations in exact.values():
        if len(locations) > 1:
            findings.append(f"exact-normalized duplicate: {', '.join(locations)}")
    for template, locations in templates.items():
        if len(locations) > 1 and len(template) >= 12 and len({normalized for location, text, normalized in fields if location in locations}) > 1:
            findings.append(f"template variant: {', '.join(locations)}")
    for index, (left_location, _, left) in enumerate(fields):
        for right_location, _, right in fields[index + 1:]:
            if left == right or min(len(left), len(right)) < 12:
                continue
            length_ratio = min(len(left), len(right)) / max(len(left), len(right))
            if length_ratio < threshold:
                continue
            ratio = difflib.SequenceMatcher(None, left, right, autojunk=False).ratio()
            if ratio >= threshold:
                findings.append(f"near duplicate ({ratio:.3f}): {left_location}, {right_location}")
    return sorted(set(findings))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1] / "Sources/CATTIKoreanPrep/Resources/Content/v2")
    parser.add_argument("--threshold", type=float, default=0.92)
    arguments = parser.parse_args()
    findings = check(arguments.root, arguments.threshold)
    if findings:
        print("similarity check failed:")
        for finding in findings:
            print(f"- {finding}")
        return 1
    print("similarity check passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
