"""Render the complete, offline dashboard. The report is data, never markup."""

from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path


_PAGE = Path(__file__).with_name("dashboard.html").read_text(encoding="utf-8")


def _policy_hash(tag):
    content = _PAGE.split(f"<{tag}>", 1)[1].split(f"</{tag}>", 1)[0]
    return b64encode(sha256(content.encode()).digest()).decode("ascii")


def render(report):
    """Build a single HTML file with no external scripts, data or stylesheets."""
    data = json.dumps(report, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
    # Even an inert JSON script can be terminated by an HTML end tag.
    data = data.replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026")
    return (_PAGE.replace("@SCRIPT_HASH@", _policy_hash("script"))
            .replace("@STYLE_HASH@", _policy_hash("style"))
            .replace("@REPORT@", data))
