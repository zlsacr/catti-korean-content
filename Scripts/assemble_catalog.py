#!/usr/bin/env python3
"""Regenerate the monolithic fallback catalog from independent content files."""

from __future__ import annotations

import argparse
from pathlib import Path

from content_common import ORIGINALITY_DECLARATION, load_corpus, write_json


def assemble(root: Path) -> dict:
    articles, objective, translation = load_corpus(root)
    return {
        "version": 2,
        "originalityDeclaration": articles.get("originalityDeclaration", ORIGINALITY_DECLARATION),
        "articles": articles["articles"],
        "objectivePapers": objective,
        "translationPapers": translation,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1] / "Sources/CATTIKoreanPrep/Resources/Content/v2")
    arguments = parser.parse_args()
    write_json(arguments.root / "catalog.json", assemble(arguments.root))
    print(f"assembled {arguments.root / 'catalog.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
