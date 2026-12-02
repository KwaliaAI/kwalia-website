#!/usr/bin/env python3
"""Build the Claude on Claude extras from the verbatim manuscript extract.

Web/text: python3 scripts/build_coc_extras.py
PDF: memcap /home/oss/.local/tools/weasyprint/venv/bin/python \
  scripts/build_coc_extras.py --book-build-dir /path/to/interior/build
Uses the existing book.css and fonts directly; no replacement print design.
"""
import argparse
import html
import re
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content/claude-on-claude/extras.md"
ASSETS = ROOT / "assets/claude-on-claude"
ADDRESS = "https://kwalia.ai/claude-on-claude/extras"
PDF_NAME = "claude-on-claude-free-extras.pdf"


def sections(text):
    return re.findall(r"^## (B\d+)\. ([^\n]+)\n(.*?)(?=^## B\d+\.|\Z)", text, re.M | re.S)


def render(body):
    # No smart punctuation: every copied prompt retains the manuscript's bytes.
    # Manuscript reference lists follow their source title without a blank line.
    # Markdown needs that blank line to recognize a list rather than prose dashes.
    lines, prepared, in_code = body.splitlines(), [], False
    for i, line in enumerate(lines):
        if line == "```":
            in_code = not in_code
        if not in_code and line.startswith("- ") and i and lines[i-1] and not lines[i-1].startswith("- "):
            prepared.append("")
        prepared.append(line)
    body = "\n".join(prepared)
    rendered = markdown.markdown(body, extensions=["fenced_code", "tables", "sane_lists"])
    # Plain source URLs become clickable; do not alter code or existing links.
    pieces = re.split(r"(<pre>.*?</pre>|<code>.*?</code>|<a\b.*?</a>)", rendered, flags=re.S)
    for i, piece in enumerate(pieces):
        if not piece.startswith(("<pre>", "<code>", "<a")):
            pieces[i] = re.sub(r'https?://[^\s<>\"]+', lambda m:
                '<a class="url" href="' + m[0].rstrip('.,;)') + '">' + m[0].rstrip('.,;)') + '</a>' + m[0][len(m[0].rstrip('.,;)')):], piece)
    rendered = "".join(pieces)
    # Named templates and numbered jobs are navigation landmarks and stay with text.
    return re.sub(r"<p><strong>(.*?)</strong>([^<]*)</p>\s*(?=<pre>)",
                  r"<h3>\1<small>\2</small></h3>\n", rendered)


def plain_text(text):
    # Retain headings, prompt newlines and each Check line, without Markdown syntax.
    in_code = False
    lines = []
    for line in text.splitlines():
        if line == "```":
            in_code = not in_code
            continue
        if not in_code:
            line = re.sub(r"^#{1,6} ", "", line)
            line = line.replace("**", "").replace("`", "")
            if line == "---":
                line = ""
        lines.append(line)
    return "\n".join(lines).strip() + "\n"


def build(book_build_dir=None):
    text = CONTENT.read_text()
    selected = sections(text)
    assert [s[0] for s in selected] == ["B2", "B3", "B6", "B7"]
    ASSETS.mkdir(parents=True, exist_ok=True)
    for index, filename in ((0, "templates.txt"), (1, "100-jobs.txt")):
        key, title, body = selected[index]
        (ASSETS / filename).write_text(plain_text(f"{key}. {title}\n\n{body}"))
    web_sections = []
    print_sections = []
    contents = []
    for key, title, body in selected:
        anchor = key.lower()
        safe_title = html.escape(title)
        contents.append(f'<li><a href="#{anchor}">{key}. {safe_title}</a></li>')
        rendered = render(body)
        counter = [0]

        def copy_block(match):
            counter[0] += 1
            code_id = f"{anchor}-copy-{counter[0]}"
            return (f'<div class="copy-block"><button type="button" hidden data-copy="{code_id}" '
                    f'aria-label="Copy {key} template {counter[0]}">Copy text</button>'
                    f'<pre><code id="{code_id}">{match[1]}</code></pre></div>')

        web = re.sub(r"<pre><code>(.*?)</code></pre>", copy_block, rendered, flags=re.S)
        web_sections.append(f'<section id="{anchor}" aria-labelledby="{anchor}-title">'
                            f'<h2 id="{anchor}-title">{key}. {safe_title}</h2>{web}</section>')
        print_sections.append(f'<section class="back" id="{anchor}"><div class="opener">'
                              f'<div class="label">{key}</div><h1 class="title" data-run="{key}">'
                              f'{safe_title}</h1></div>{rendered}</section>')
    template = (ROOT / "templates/coc-extras.html").read_text()
    template = template.replace("{{PRACTICE}}", (ROOT / "content/claude-on-claude/practice-links.html").read_text())
    page = template.replace("{{CONTENTS}}", "\n".join(contents)).replace("{{SECTIONS}}", "\n".join(web_sections))
    page_dir = ROOT / "claude-on-claude"
    page_dir.mkdir(exist_ok=True)
    (page_dir / "extras.html").write_text(page)
    if book_build_dir:
        from weasyprint import HTML, CSS
        from weasyprint.text.fonts import FontConfiguration
        book_build_dir = Path(book_build_dir).resolve()
        font_config = FontConfiguration()
        css = CSS(filename=str(book_build_dir / "book.css"), font_config=font_config)
        override = CSS(filename=str(ROOT / "content/claude-on-claude/extras-print.css"), font_config=font_config)
        document = ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
                    '<title>Claude on Claude: free extras</title><meta name="author" content="Adam Rudge">'
                    '<meta name="description" content="Free extras from Claude on Claude, Kwalia Books.">'
                    '</head><body><div class="front"><section class="extras-cover">'
                    '<p class="imprint">Kwalia Books</p><h1>Claude on Claude:<br><i>free extras</i></h1>'
                    '<p class="coverline">Free with Claude on Claude by Adam Rudge, Kwalia Books</p>'
                    '<p class="cover-summary">Templates to copy. 100 jobs to try.<br>Quotes and reference pages.</p>'
                    f'<p class="address"><a href="{ADDRESS}">kwalia.ai/claude-on-claude/extras</a></p></section>'
                    '<section class="extras-contents"><h1 class="toch">In this download</h1>'
                    '<div class="toc"><ul>' + "".join(contents) + '</ul></div>'
                    '<p>These are sections B2, B3, B6 and B7 from <i>Claude on Claude</i>. '
                    'Chapter and section numbers refer to the book.</p>'
                    '<p>The templates and jobs are also available to copy or download as plain text at '
                    f'<a href="{ADDRESS}">kwalia.ai/claude-on-claude/extras</a>.</p>'
                    '<p>Fill the gaps in square brackets with your own details. Practise on made-up files '
                    'first. Use a copy of your papers and take out what the job does not need. '
                    'Check what Claude gives you against the original.</p>'
                    '</section></div><main class="main">' + "".join(print_sections) + '</main></body></html>')
        pdf = HTML(string=document, base_url=str(ROOT)).render(stylesheets=[css, override], font_config=font_config)
        pdf.write_pdf(ASSETS / PDF_NAME)
        print(f"PDF: {len(pdf.pages)} pages")
    print(f"Web: {page_dir / 'extras.html'}; text downloads: templates.txt, 100-jobs.txt")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--book-build-dir", type=Path)
    build(parser.parse_args().book_build_dir)
