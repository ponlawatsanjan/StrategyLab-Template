"""Check the published guides and blank forms without reading a user's study."""

import json
from pathlib import Path
import re
import unittest
from urllib.parse import unquote, urlsplit

from lab.contracts import NAMES
from lab.records import FIELDS


ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "templates"
FORMS = sorted((TEMPLATES / "workflow").glob("*.md")) + sorted((TEMPLATES / "validation").glob("*.md"))
PROMPTS = sorted((TEMPLATES / "roles").glob("*.md"))


def text(path):
    return path.read_text(encoding="utf-8")


class DocumentationTests(unittest.TestCase):
    def test_discovery_guides_and_role_links(self):
        guide = text(ROOT / "docs/REVIEW_DOT.md")
        self.assertEqual({p.stem for p in PROMPTS},
                         {"review", "dot", "developer-1", "developer-2"})
        for prompt in PROMPTS:
            self.assertIn(prompt.relative_to(ROOT).as_posix(), guide)
        loop = text(ROOT / "docs/LOOP.md")
        for action in ("start", "status", "claim", "submit", "run", "recover"):
            self.assertIn(f"lab loop {action}", loop)

    def test_one_chat_workflow(self):
        for page in ("README.md", "START_HERE.md", "AGENTS.md", "docs/CHAT_SETUP.md",
                     "docs/LOOP.md", "docs/METHODS.md"):
            with self.subTest(page=page):
                contents = text(ROOT / page)
                self.assertIn("REVIEW_DOT.md", contents)
                self.assertNotRegex(contents, r"(?i)\b(?:15|fifteen)[ -]minutes?\b")
        self.assertIn("every five minutes", text(TEMPLATES / "roles/dot.md"))

    def test_blank_run_record(self):
        record = json.loads(text(TEMPLATES / "workflow" / "record.json"))
        self.assertEqual(set(record), FIELDS)
        self.assertTrue(all(value is None for value in record.values()))

    def test_quickstart(self):
        readme = text(ROOT / "README.md")
        start = text(ROOT / "START_HERE.md")
        self.assertIn("START_HERE.md", readme)
        self.assertIn("UNCONFIGURED", readme + start)
        guides = "\n".join([readme, start, text(ROOT / "docs/METHODS.md")])
        for command in ("status", "init", "check", "freeze", "verify"):
            with self.subTest(command=command):
                self.assertRegex(guides, rf"-m\s+lab\s+{command}\b")

    def test_local_links(self):
        pages = [ROOT / f for f in ("README.md", "START_HERE.md", "AGENTS.md")]
        pages.extend((ROOT / "docs").rglob("*.md"))
        for page in pages + FORMS + PROMPTS:
            for href in re.findall(r"\]\(([^)\s]+)\)", text(page)):
                with self.subTest(page=page.name, link=href):
                    url = urlsplit(href)
                    if url.scheme in {"https", "http", "mailto"}:
                        continue
                    self.assertFalse(url.scheme or url.netloc)
                    if not url.path:
                        continue
                    path = Path(unquote(url.path))
                    self.assertFalse(path.is_absolute())
                    target = (page.parent / path).resolve()
                    self.assertTrue(target.is_relative_to(ROOT))
                    self.assertTrue(target.exists(), target)

    def test_blank_design(self):
        files = sorted((TEMPLATES / "design").glob("*.json"))
        self.assertCountEqual([path.stem for path in files], NAMES)
        for path in files:
            fields = json.loads(text(path))
            self.assertEqual(fields.pop("schema_version"), 1)
            if path.stem == "identity":
                self.assertEqual(fields.pop("authority"), "NONE")
            for name, value in fields.items():
                with self.subTest(file=path.name, field=name):
                    self.assertIn(value, [None, [], {}])

    def test_blank_forms_and_coverage(self):
        methods = text(ROOT / "docs/METHODS.md")
        questions = []
        for form in FORMS:
            self.assertIn(form.relative_to(ROOT).as_posix(), methods)
            # Only the prompt column can contain text, except for open questions.
            rows = 0
            width = None
            for line in text(form).splitlines():
                if not line.startswith("|"):
                    width = None
                    continue
                cells = [cell.strip() for cell in line.strip("|").split("|")]
                if width is None:
                    width = len(cells)
                    continue
                self.assertEqual(len(cells), width, line)
                if all(cell == "---" for cell in cells):
                    continue
                rows += 1
                number = re.match(r"(\d+)\. .+\?$", cells[0])
                if form.name == "coverage.md" and number:
                    questions.append(int(number[1]))
                    self.assertEqual(cells[1:], ["Open", "", "", ""])
                else:
                    self.assertFalse(any(cells[1:]), line)
            self.assertGreater(rows, 0, form)
        self.assertEqual(questions, list(range(1, 15)))
