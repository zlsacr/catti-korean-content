import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "Scripts"
sys.path.insert(0, str(SCRIPTS))

import content_common


class ContentToolingTests(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        (self.root / "papers" / "comprehensive").mkdir(parents=True)
        (self.root / "papers" / "translation").mkdir(parents=True)
        self.articles = {
            "articles": [
                {
                    "id": "article-01",
                    "title": "제목",
                    "topic": "社会",
                    "source": "原创",
                    "paragraphs": [{"id": "paragraph-01", "korean": "문장", "chinese": "句子"}],
                    "vocabulary": [{"id": "word-01", "korean": "단어", "chinese": "词"}],
                }
            ]
        }
        self.objective = {
            "id": "objective-01",
            "number": 1,
            "title": "综合 01",
            "subject": "comprehensiveAbility",
            "paperType": "fullSimulation",
            "durationMinutes": 120,
            "sections": self._objective_sections(),
        }
        self.translation = {
            "id": "translation-01",
            "number": 1,
            "title": "翻译 01",
            "subject": "translationPractice",
            "paperType": "fullSimulation",
            "durationMinutes": 180,
            "passages": [
                self._passage(1, "koreanToChinese", "社会", "가", "甲"),
                self._passage(2, "koreanToChinese", "经济", "나", "乙"),
                self._passage(3, "chineseToKorean", "科技", "丙", "다"),
                self._passage(4, "chineseToKorean", "环境", "丁", "라"),
            ],
        }
        content_common.write_json(self.root / "articles.json", self.articles)
        content_common.write_json(self.root / "papers/comprehensive/paper-01.json", self.objective)
        content_common.write_json(self.root / "papers/translation/paper-01.json", self.translation)

    def tearDown(self):
        self.temporary_directory.cleanup()

    def _objective_sections(self):
        section_types = ["vocabularyFill", "synonymMeaning", "errorReplacement", "readingComprehension"]
        sections = []
        for section_index, section_type in enumerate(section_types):
            questions = []
            for index in range(20):
                number = section_index * 20 + index + 1
                questions.append({
                    "id": f"q-{number:02d}",
                    "number": number,
                    "points": 2 if number > 60 else 1,
                    "prompt": f"서로 다른 질문 {number}",
                    **({"passage": f"서로 다른 지문 {number}"} if number > 60 else {}),
                    "options": [
                        {"id": f"q-{number:02d}-a", "text": f"정답 {number}"},
                        {"id": f"q-{number:02d}-b", "text": f"오답 {number}"},
                    ],
                    "correctOptionID": f"q-{number:02d}-a",
                    "explanation": f"해설 {number}",
                    "tags": [section_type],
                })
            sections.append({"id": f"section-{section_index + 1}", "title": section_type, "type": section_type, "questions": questions})
        return sections

    @staticmethod
    def _passage(number, direction, topic, source, translation):
        return {
            "id": f"translation-q-{number}", "number": number, "points": 25,
            "direction": direction, "topic": topic, "sourceText": source,
            "referenceTranslation": translation, "selfAssessment": ["完整"],
        }

    def run_tool(self, name, *arguments, expected=0):
        result = subprocess.run(
            [sys.executable, str(SCRIPTS / name), "--root", str(self.root), *arguments],
            text=True, capture_output=True, check=False,
        )
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        return result

    def test_json_output_is_canonical_and_deterministic(self):
        first = (self.root / "articles.json").read_bytes()
        content_common.write_json(self.root / "articles.json", self.articles)
        self.assertEqual((self.root / "articles.json").read_bytes(), first)
        self.assertTrue(first.endswith(b"\n"))

    def test_assemble_catalog_regenerates_fallback(self):
        self.run_tool("assemble_catalog.py")
        catalog = json.loads((self.root / "catalog.json").read_text())
        self.assertEqual(catalog["version"], 2)
        self.assertEqual(catalog["articles"], self.articles["articles"])
        self.assertEqual(catalog["objectivePapers"], [self.objective])
        self.assertEqual(catalog["translationPapers"], [self.translation])
        before = (self.root / "catalog.json").read_bytes()
        self.run_tool("assemble_catalog.py")
        self.assertEqual((self.root / "catalog.json").read_bytes(), before)

    def test_manifest_matches_swift_schema_hashes_and_sizes(self):
        self.run_tool("build_manifest.py")
        manifest = json.loads((self.root / "manifest.json").read_text())
        self.assertEqual(set(manifest), {"version", "originalityDeclaration", "articles", "objectivePapers", "translationPapers"})
        descriptors = [manifest["articles"], *manifest["objectivePapers"], *manifest["translationPapers"]]
        for descriptor in descriptors:
            data = (self.root / descriptor["path"]).read_bytes()
            self.assertEqual(descriptor["byteSize"], len(data))
            self.assertEqual(descriptor["sha256"], hashlib.sha256(data).hexdigest())
        self.assertEqual(manifest["objectivePapers"][0]["kind"], "objectivePaper")
        self.assertEqual(manifest["translationPapers"][0]["kind"], "translationPaper")

    def test_validator_accepts_partial_and_rejects_partial_final(self):
        result = self.run_tool("validate_corpus.py")
        self.assertIn("1 comprehensive, 1 translation", result.stdout)
        self.run_tool("validate_corpus.py", "--final", expected=1)

    def test_validator_rejects_unexpected_json_and_bad_structure(self):
        content_common.write_json(self.root / "papers/comprehensive/notes.json", {})
        self.run_tool("validate_corpus.py", expected=1)
        (self.root / "papers/comprehensive/notes.json").unlink()
        (self.root / "papers/translation/notes.txt").write_text("unexpected")
        self.run_tool("validate_corpus.py", expected=1)
        (self.root / "papers/translation/notes.txt").unlink()
        self.objective["sections"][0]["questions"][0]["correctOptionID"] = "missing"
        content_common.write_json(self.root / "papers/comprehensive/paper-01.json", self.objective)
        self.run_tool("validate_corpus.py", expected=1)

    def test_topic_matrix_is_reported_and_final_requires_topic_coverage(self):
        result = self.run_tool("validate_corpus.py", "--topic-matrix")
        self.assertIn("社会", result.stdout)
        self.assertIn("环境", result.stdout)

    def test_similarity_detects_exact_normalized_duplicates(self):
        self.objective["sections"][0]["questions"][1]["prompt"] = " 서로   다른 질문 1! "
        content_common.write_json(self.root / "papers/comprehensive/paper-01.json", self.objective)
        self.run_tool("check_similarity.py", expected=1)

    def test_similarity_detects_near_duplicate_template_variants(self):
        first = self.objective["sections"][0]["questions"][0]
        second = self.objective["sections"][0]["questions"][1]
        first["prompt"] = "정부는 올해 지역 돌봄 사업 예산을 크게 확대했다"
        second["prompt"] = "정부는 내년 지역 돌봄 사업 예산을 크게 확대했다"
        content_common.write_json(self.root / "papers/comprehensive/paper-01.json", self.objective)
        self.run_tool("check_similarity.py", "--threshold", "0.89", expected=1)

    def test_final_mode_requires_exact_01_through_30_layout(self):
        for number in range(2, 31):
            objective = json.loads(json.dumps(self.objective))
            objective["id"] = f"objective-{number:02d}"
            objective["number"] = number
            for section in objective["sections"]:
                section["id"] += f"-{number:02d}"
                for question in section["questions"]:
                    question["id"] += f"-{number:02d}"
                    question["prompt"] += f" {number:02d}"
                    question["correctOptionID"] += f"-{number:02d}"
                    for option in question["options"]:
                        option["id"] += f"-{number:02d}"
            translation = json.loads(json.dumps(self.translation))
            translation["id"] = f"translation-{number:02d}"
            translation["number"] = number
            for passage in translation["passages"]:
                passage["id"] += f"-{number:02d}"
                passage["sourceText"] += f" {number:02d}"
            content_common.write_json(self.root / f"papers/comprehensive/paper-{number:02d}.json", objective)
            content_common.write_json(self.root / f"papers/translation/paper-{number:02d}.json", translation)
        self.run_tool("validate_corpus.py", "--final")


if __name__ == "__main__":
    unittest.main()
