#!/usr/bin/env python3
"""Validate content structure, layout, IDs, topic coverage, and generated artifacts."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

from content_common import (
    ContentError, EXPECTED_SECTION_TYPES, load_corpus, paper_files, require,
    require_nonempty_string, validate_unique_ids,
)

ALLOWED_ROOT_JSON = {"articles.json", "catalog.json", "manifest.json"}
REQUIRED_TOPICS = {"社会", "经济", "科技", "环境"}


def validate_articles(document: Any) -> Counter:
    require(isinstance(document, dict) and set(document) <= {"articles", "originalityDeclaration"}, "articles.json has unexpected keys")
    articles = document.get("articles")
    require(isinstance(articles, list) and articles, "articles must be a non-empty list")
    topics = Counter()
    for article in articles:
        require(isinstance(article, dict), "article must be an object")
        for key in ("id", "title", "topic", "source"):
            require_nonempty_string(article.get(key), f"article.{key}")
        require(isinstance(article.get("paragraphs"), list) and article["paragraphs"], f"{article['id']} needs paragraphs")
        require(isinstance(article.get("vocabulary"), list), f"{article['id']} vocabulary must be a list")
        for paragraph in article["paragraphs"]:
            for key in ("id", "korean", "chinese"):
                require_nonempty_string(paragraph.get(key), f"{article['id']}.paragraph.{key}")
        for word in article["vocabulary"]:
            for key in ("id", "korean", "chinese"):
                require_nonempty_string(word.get(key), f"{article['id']}.vocabulary.{key}")
        topics[article["topic"]] += 1
    return topics


def validate_objective(paper: Any, expected_number: int) -> Counter:
    require(isinstance(paper, dict), "comprehensive paper must be an object")
    require(paper.get("number") == expected_number, f"comprehensive paper-{expected_number:02d} number mismatch")
    require(paper.get("subject") == "comprehensiveAbility", f"comprehensive paper-{expected_number:02d} subject mismatch")
    require(paper.get("paperType") == "fullSimulation", f"comprehensive paper-{expected_number:02d} must be fullSimulation")
    require(paper.get("durationMinutes") == 120, f"comprehensive paper-{expected_number:02d} duration must be 120")
    require_nonempty_string(paper.get("id"), "comprehensive.id")
    require_nonempty_string(paper.get("title"), "comprehensive.title")
    sections = paper.get("sections")
    require(isinstance(sections, list) and len(sections) == 4, f"comprehensive paper-{expected_number:02d} needs four sections")
    require(tuple(section.get("type") for section in sections) == EXPECTED_SECTION_TYPES, f"comprehensive paper-{expected_number:02d} section order mismatch")
    questions = []
    topics = Counter()
    for section in sections:
        require_nonempty_string(section.get("id"), "section.id")
        require_nonempty_string(section.get("title"), "section.title")
        require(isinstance(section.get("questions"), list) and len(section["questions"]) == 20, f"{section['id']} needs 20 questions")
        questions.extend(section["questions"])
    require([question.get("number") for question in questions] == list(range(1, 81)), f"comprehensive paper-{expected_number:02d} question numbers must be 1...80")
    require(sum(question.get("points", 0) for question in questions) == 100, f"comprehensive paper-{expected_number:02d} points must total 100")
    for question in questions:
        identifier = question.get("id", "question")
        require_nonempty_string(question.get("id"), "question.id")
        require_nonempty_string(question.get("prompt"), f"{identifier}.prompt")
        require_nonempty_string(question.get("explanation"), f"{identifier}.explanation")
        options = question.get("options")
        require(isinstance(options, list) and len(options) >= 2, f"{identifier} needs at least two options")
        option_ids = set()
        for option in options:
            require_nonempty_string(option.get("id"), f"{identifier}.option.id")
            require_nonempty_string(option.get("text"), f"{identifier}.option.text")
            option_ids.add(option["id"])
        require(question.get("correctOptionID") in option_ids, f"{identifier} correctOptionID does not identify an option")
        require(isinstance(question.get("tags"), list) and question["tags"] and all(isinstance(tag, str) and tag.strip() for tag in question["tags"]), f"{identifier} needs tags")
        if question["number"] > 60:
            require_nonempty_string(question.get("passage"), f"{identifier}.passage")
        for tag in question["tags"]:
            topics[tag] += 1
    return topics


def validate_translation(paper: Any, expected_number: int) -> Counter:
    require(isinstance(paper, dict), "translation paper must be an object")
    require(paper.get("number") == expected_number, f"translation paper-{expected_number:02d} number mismatch")
    require(paper.get("subject") == "translationPractice", f"translation paper-{expected_number:02d} subject mismatch")
    require(paper.get("paperType") == "fullSimulation", f"translation paper-{expected_number:02d} must be fullSimulation")
    require(paper.get("durationMinutes") == 180, f"translation paper-{expected_number:02d} duration must be 180")
    require_nonempty_string(paper.get("id"), "translation.id")
    require_nonempty_string(paper.get("title"), "translation.title")
    passages = paper.get("passages")
    require(isinstance(passages, list) and len(passages) == 4, f"translation paper-{expected_number:02d} needs four passages")
    require([passage.get("number") for passage in passages] == [1, 2, 3, 4], f"translation paper-{expected_number:02d} passage numbers mismatch")
    require([passage.get("direction") for passage in passages].count("koreanToChinese") == 2, f"translation paper-{expected_number:02d} needs two Korean-to-Chinese passages")
    require([passage.get("direction") for passage in passages].count("chineseToKorean") == 2, f"translation paper-{expected_number:02d} needs two Chinese-to-Korean passages")
    topics = Counter()
    for passage in passages:
        identifier = passage.get("id", "passage")
        for key in ("id", "topic", "sourceText", "referenceTranslation"):
            require_nonempty_string(passage.get(key), f"{identifier}.{key}")
        require(passage.get("points") == 25, f"{identifier} points must be 25")
        require(isinstance(passage.get("selfAssessment"), list) and passage["selfAssessment"] and all(isinstance(item, str) and item.strip() for item in passage["selfAssessment"]), f"{identifier} needs selfAssessment")
        topics[passage["topic"]] += 1
    return topics


def validate_files(root: Path) -> None:
    allowed = {root / name for name in ALLOWED_ROOT_JSON}
    allowed.update(path for _, path in paper_files(root, "comprehensive"))
    allowed.update(path for _, path in paper_files(root, "translation"))
    allowed_directories = {root / "papers", root / "papers/comprehensive", root / "papers/translation"}
    for path in root.rglob("*"):
        relative = path.relative_to(root).as_posix()
        if path.is_dir():
            require(path in allowed_directories, f"unexpected directory: {relative}")
        else:
            require(path in allowed, f"unexpected file: {relative}")


def topic_matrix(article_topics: Counter, objective_topics: Counter, translation_topics: Counter) -> str:
    lines = ["topic\tarticles\tcomprehensive-tags\ttranslation"]
    for topic in sorted(set(article_topics) | set(objective_topics) | set(translation_topics)):
        lines.append(f"{topic}\t{article_topics[topic]}\t{objective_topics[topic]}\t{translation_topics[topic]}")
    return "\n".join(lines)


def validate(root: Path, final: bool) -> tuple[Counter, Counter, Counter]:
    validate_files(root)
    articles, objective, translation = load_corpus(root)
    objective_files = paper_files(root, "comprehensive")
    translation_files = paper_files(root, "translation")
    require(len(objective) == len(objective_files) and len(translation) == len(translation_files), "paper load mismatch")
    if final:
        require([number for number, _ in objective_files] == list(range(1, 31)), "final comprehensive layout must be paper-01 through paper-30")
        require([number for number, _ in translation_files] == list(range(1, 31)), "final translation layout must be paper-01 through paper-30")
    else:
        require(objective_files and translation_files, "partial corpus needs at least one paper of each kind")
    article_topics = validate_articles(articles)
    objective_topics = Counter()
    translation_topics = Counter()
    for (number, _), paper in zip(objective_files, objective):
        objective_topics.update(validate_objective(paper, number))
    for (number, _), paper in zip(translation_files, translation):
        translation_topics.update(validate_translation(paper, number))
    validate_unique_ids([articles, *objective, *translation])
    if final:
        require(REQUIRED_TOPICS <= set(article_topics) | set(translation_topics), f"final topic coverage missing {sorted(REQUIRED_TOPICS - (set(article_topics) | set(translation_topics)))}")
    return article_topics, objective_topics, translation_topics


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1] / "Sources/CATTIKoreanPrep/Resources/Content/v2")
    parser.add_argument("--final", action="store_true")
    parser.add_argument("--topic-matrix", action="store_true")
    arguments = parser.parse_args()
    try:
        topics = validate(arguments.root, arguments.final)
    except ContentError as error:
        print(f"validation failed: {error}")
        return 1
    if arguments.topic_matrix:
        print(topic_matrix(*topics))
    print(f"valid corpus: {len(paper_files(arguments.root, 'comprehensive'))} comprehensive, {len(paper_files(arguments.root, 'translation'))} translation")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
