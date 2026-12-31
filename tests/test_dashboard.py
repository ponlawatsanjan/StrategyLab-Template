"""Check the standalone dashboard's data boundary without starting a browser."""

from base64 import b64encode
from hashlib import sha256
from html.parser import HTMLParser
import json
import unittest

from lab.dashboard import render


class Markup(HTMLParser):
    def __init__(self, page):
        super().__init__()
        self.elements = []
        self.feed(page)
        self.close()

    def handle_starttag(self, tag, attrs):
        self.elements.append((tag, dict(attrs)))


class DashboardTests(unittest.TestCase):
    def test_report_cannot_inject_markup(self):
        attack = '</ScRipT><img src=x onerror="alert(1)"><script><!--'
        text = attack + "\u2028\u2029 & < > @REPORT@ @SCRIPT_HASH@ @STYLE_HASH@"
        report = {"study_id": text, "candidates": [{"name": text, "evidence": text}]}
        page = render(report)
        self.assertEqual(Markup(page).elements, Markup(render({})).elements)
        self.assertNotIn(attack, page)
        data = page.split('<script type="application/json" id="report">')[1].split("</script>")[0]
        self.assertEqual(json.loads(data), report)
        for method in ("innerHTML", "insertAdjacentHTML", "document.write(", "eval("):
            self.assertNotIn(method, page)

    def test_self_contained_and_restricted(self):
        page = render({"candidates": []})
        elements = Markup(page).elements
        for tag, attrs in elements:
            self.assertFalse({"src", "href", "action"} & attrs.keys(), tag)
        policy = next(attrs["content"] for tag, attrs in elements
                      if tag == "meta" and attrs.get("http-equiv") == "Content-Security-Policy")
        self.assertIn("default-src 'none'", policy)
        for tag in ("script", "style"):
            content = page.split(f"<{tag}>")[1].split(f"</{tag}>")[0]
            checksum = b64encode(sha256(content.encode()).digest()).decode("ascii")
            self.assertIn(f"{tag}-src 'sha256-{checksum}'", policy)

    def test_invalid_numbers_fail_before_export(self):
        for value in (float("nan"), float("inf"), float("-inf")):
            with self.assertRaises(ValueError):
                render({"score": value})
