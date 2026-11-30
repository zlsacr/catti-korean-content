#!/usr/bin/env python3
"""Build a deterministic manifest matching Swift ContentManifest coding keys."""

from __future__ import annotations

import argparse
from pathlib import Path

from content_common import ORIGINALITY_DECLARATION, descriptor, paper_files, read_json, write_json


def build(root: Path) -> dict:
    articles_path = root / "articles.json"
    articles_document = read_json(articles_path)
    objective = []
    for number, path in paper_files(root, "comprehensive"):
        document = read_json(path)
        objective.append(descriptor(path, root, document["id"], "objectivePaper", number))
    translation = []
    for number, path in paper_files(root, "translation"):
        document = read_json(path)
        translation.append(descriptor(path, root, document["id"], "translationPaper", number))
    return {
        "version": 2,
        "originalityDeclaration": articles_document.get("originalityDeclaration", ORIGINALITY_DECLARATION),
        "articles": descriptor(articles_path, root, "articles", "articles"),
        "objectivePapers": objective,
        "translationPapers": translation,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1] / "Sources/CATTIKoreanPrep/Resources/Content/v2")
    arguments = parser.parse_args()
    write_json(arguments.root / "manifest.json", build(arguments.root))
    print(f"built {arguments.root / 'manifest.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
