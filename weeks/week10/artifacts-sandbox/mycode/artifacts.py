# artifacts.py — things the agent MAKES for a person to SEE.
#
# An HTML page, an SVG chart, a markdown report: printed in a terminal they are
# a wall of angle brackets. So the tool saves them to a known folder and
# answers with a URL. The preview server (step 2) serves that folder.
import re

from tools import WORKSPACE

ART_DIR = WORKSPACE / ".mycode" / "artifacts"
PREVIEW_PORT = 4610


def write_artifact(name: str, kind: str, content: str) -> str:
    """Save something for the user to look at in a browser: a chart, a page,
    a report. kind is "html", "svg" or "md". The content must be complete on
    its own: put all CSS and JavaScript inside it, no links to other files.
    Returns the URL where the user can see it."""
    if kind not in ("html", "svg", "md"):
        return f"Error: kind must be html, svg or md, not {kind!r}"
    if re.search(r"""(src|href)=["']?(https?:)?//""", content):   # the rule, checked
        return ("Error: the artifact loads something from the internet. "
                "Put all CSS and JavaScript inside it, and draw charts with inline SVG.")

    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    if kind == "md":                      # a browser can't show markdown:
        content = markdown_page(content)  # wrap it in a small HTML page
        kind = "html"

    ART_DIR.mkdir(parents=True, exist_ok=True)
    file_name = f"{slug}.{kind}"
    (ART_DIR / file_name).write_text(content)
    return f"Saved. The user can see it at http://localhost:{PREVIEW_PORT}/{file_name}"


def markdown_page(md):
    """Just enough markdown to start: headings, code blocks, paragraphs."""
    html = re.sub(r"^# (.+)$", r"<h1>\1</h1>", md, flags=re.MULTILINE)
    html = re.sub(r"^## (.+)$", r"<h2>\1</h2>", html, flags=re.MULTILINE)
    html = re.sub(r"```\w*\n(.*?)```", r"<pre>\1</pre>", html, flags=re.DOTALL)
    return f"<!doctype html><meta charset='utf-8'><body>{html}</body>"
