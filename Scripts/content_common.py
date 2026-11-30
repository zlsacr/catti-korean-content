#!/usr/bin/env python3
"""Shared deterministic content-corpus helpers using only the standard library."""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from pathlib import Path
from typing import Any, Iterable

ORIGINALITY_DECLARATION = "本目录全部韩文、中文模拟题、阅读文章与翻译篇章均为本项目原创编写，仅用于 CATTI 备考练习，不摘录或改写任何真实试题。"
PAPER_PATTERN = re.compile(r"paper-(\d{2})\.json\Z")
EXPECTED_SECTION_TYPES = ("vocabularyFill", "synonymMeaning", "errorReplacement", "readingComprehension")


class ContentError(ValueError):
    pass


def read_json(path: Path) -> Any:
    try:
        with path.open("r", encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ContentError(f"cannot read {path}: {error}") from error


def json_bytes(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json_bytes(value)
    if path.exists() and path.read_bytes() == data:
        return
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_bytes(data)
    temporary.replace(path)


def paper_files(root: Path, category: str) -> list[tuple[int, Path]]:
    directory = root / "papers" / category
    if not directory.is_dir():
        return []
    result = []
    for path in sorted(directory.iterdir(), key=lambda item: item.name):
        match = PAPER_PATTERN.fullmatch(path.name) if path.is_file() else None
        if match:
            result.append((int(match.group(1)), path))
    return result


def load_corpus(root: Path) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    articles = read_json(root / "articles.json")
    objective = [read_json(path) for _, path in paper_files(root, "comprehensive")]
    translation = [read_json(path) for _, path in paper_files(root, "translation")]
    return articles, objective, translation


def descriptor(path: Path, root: Path, identifier: str, kind: str, number: int | None = None) -> dict[str, Any]:
    data = path.read_bytes()
    result: dict[str, Any] = {
        "id": identifier,
        "kind": kind,
        "path": path.relative_to(root).as_posix(),
        "sha256": hashlib.sha256(data).hexdigest(),
        "byteSize": len(data),
    }
    if number is not None:
        result["number"] = number
    return result


def normalized_text(text: str) -> str:
    normalized = unicodedata.normalize("NFKC", text).casefold()
    return "".join(character for character in normalized if character.isalnum())


def iter_text_fields(value: Any, prefix: str = "") -> Iterable[tuple[str, str]]:
    textual_keys = {"title", "korean", "chinese", "prompt", "passage", "text", "explanation", "sourceText", "referenceTranslation"}
    if isinstance(value, dict):
        identifier = value.get("id", prefix)
        for key, child in value.items():
            location = f"{identifier}.{key}" if identifier else key
            if key in textual_keys and isinstance(child, str) and child.strip():
                yield location, child
            elif isinstance(child, (dict, list)):
                yield from iter_text_fields(child, location)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from iter_text_fields(child, f"{prefix}[{index}]")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ContentError(message)


def require_nonempty_string(value: Any, location: str) -> None:
    require(isinstance(value, str) and bool(value.strip()), f"{location} must be a non-empty string")


def validate_unique_ids(values: Iterable[Any]) -> None:
    seen: dict[str, str] = {}

    def visit(value: Any, location: str) -> None:
        if isinstance(value, dict):
            identifier = value.get("id")
            if identifier is not None:
                require_nonempty_string(identifier, f"{location}.id")
                require(identifier not in seen, f"duplicate id {identifier!r} at {location} and {seen.get(identifier)}")
                seen[identifier] = location
            for key, child in value.items():
                visit(child, f"{location}.{key}")
        elif isinstance(value, list):
            for index, child in enumerate(value):
                visit(child, f"{location}[{index}]")

    for index, value in enumerate(values):
        visit(value, f"document[{index}]")


def expected_paths(root: Path) -> set[Path]:
    paths = {root / "articles.json", root / "catalog.json", root / "manifest.json"}
    for category in ("comprehensive", "translation"):
        paths.update(path for _, path in paper_files(root, category))
    return paths
