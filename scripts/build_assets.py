#!/usr/bin/env python3
"""Draw the README's project thumbnails, and check every image it shows.

- assets/projects/<name>.svg: the cover of each open source project the README
  lists, with rounded corners. Its source, assets/site/<name>-card.svg, is a copy
  of the cover brunosouzas.com shows on the project's page.
- `thumbnail()` draws the same for each of the latest articles, for
  scripts/update_articles.py.

The header and the Find me icons are not drawn here: assets/design-system/ holds
them as the design system's cover command writes them (see AGENTS.md).

GitHub shows README images through <img>, so every SVG is self-contained:
no external references, no scripts, fixed colours, and no CSS except the one
form the design system writes into its images (its ADR 0008): a <style>
that holds only @font-face rules whose fonts are embedded as data: URLs.
`problems()` checks that rule, for these files and for the covers downloaded
from the site.

Usage: python3 scripts/build_assets.py
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "assets" / "site"
PROJECTS = ROOT / "assets" / "projects"

SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)

# The design system's font.sans, for a cover whose <text> inherits its family.
FONT = "'IBM Plex Sans', 'Helvetica Neue', Helvetica, Arial, sans-serif"

FONT_FACE_BLOCK = re.compile(r"@font-face\s*\{([^{}]*)\}", re.IGNORECASE)
CSS_URL = re.compile(r"url\(\s*['\"]?\s*([^'\")\s]*)", re.IGNORECASE)
NOT_FRAGMENT_URL = re.compile(r"url\(\s*['\"]?\s*(?![\s'\"#])", re.IGNORECASE)  # a url() that is not a #fragment
# Checked on the raw text too: a processing instruction (<?xml-stylesheet href=...?>) never reaches the tree.
RAW_FORBIDDEN = {
    "an external or internal link": re.compile(r"\bhref\s*=", re.IGNORECASE),
    "an external url()": re.compile(r"url\(\s*['\"]?\s*(?:https?:|//)", re.IGNORECASE),
    "currentColor": re.compile(r"currentColor", re.IGNORECASE),
}
PROBLEMS = (
    "not well-formed XML",
    "an external or internal link",
    "a <style> block other than embedded @font-face fonts",
    "a CSS escape",
    "an external url()",
    "a <script>",
    "an event handler",
    "an embedded image or object",
    "currentColor",
    "a blur or gradient",
    "inline CSS",
)


def embedded_fonts(css: str) -> bool:
    """True when a <style> holds only @font-face rules whose every url() is an embedded font.

    A backslash (a CSS escape such as `u\\72l(`) is refused outright: it could spell a url()
    or a property the patterns here do not see.
    """
    blocks = FONT_FACE_BLOCK.findall(css)
    if "\\" in css or not blocks or FONT_FACE_BLOCK.sub("", css).strip():
        return False
    for block in blocks:
        urls = CSS_URL.findall(block)
        if len(urls) != len(re.findall(r"url\(", block, re.IGNORECASE)):
            return False
        if not urls or not all(u.lower().startswith("data:font/") for u in urls):
            return False
    return True


def local_name(name: str) -> str:
    """An element or attribute name without its namespace ({uri}name) or prefix (p:name)."""
    return name.rsplit("}", 1)[-1].rsplit(":", 1)[-1]


def problems(svg: str) -> list[str]:
    """Why an SVG would not render as-is through <img> on GitHub; empty when it is fine.

    The checks run on the parsed tree, so a namespace prefix (<s:script>), spacing
    (href =) or quoting (style='...') does not hide a construct; a few also run on
    the raw text, which holds what the tree drops.
    """
    found = {what for what, pattern in RAW_FORBIDDEN.items() if pattern.search(svg)}
    try:
        root = ET.fromstring(svg)
    except ET.ParseError:
        return ["not well-formed XML"]
    for element in root.iter():
        name = local_name(element.tag).lower() if isinstance(element.tag, str) else ""
        if name == "style":
            css = "".join(element.itertext())
            if "\\" in css:
                found.add("a CSS escape")
            if not embedded_fonts(css):
                found.add("a <style> block other than embedded @font-face fonts")
        elif name == "script":
            found.add("a <script>")
        elif name in ("image", "foreignobject"):
            found.add("an embedded image or object")
        elif name == "filter" or name.endswith("gradient"):
            found.add("a blur or gradient")
        for attribute, value in element.attrib.items():
            key = local_name(attribute).lower()
            if key == "href":
                found.add("an external or internal link")
            elif key.startswith("on"):
                found.add("an event handler")
            elif key in ("style", "class"):
                found.add("inline CSS")
            elif key == "filter":
                found.add("a blur or gradient")
            if "\\" in value:
                found.add("a CSS escape")
            if NOT_FRAGMENT_URL.search(value):
                found.add("an external url()")
            if "currentcolor" in value.lower():
                found.add("currentColor")
    return [what for what in PROBLEMS if what in found]


def tag(element: ET.Element) -> str:
    return element.tag.rsplit("}", 1)[-1]


def drop_ns(markup: str) -> str:
    """ElementTree writes the default namespace on each fragment; the outer svg already declares it."""
    return markup.replace(f' xmlns="{SVG_NS}"', "")


def inner(root: ET.Element) -> str:
    """The drawing of a source SVG without its title and desc."""
    kept = [child for child in root if tag(child) not in ("title", "desc")]
    return drop_ns("".join(ET.tostring(e, encoding="unicode") for e in kept))


def nested(root: ET.Element, x: float, y: float, width: float, height: float | None = None) -> str:
    """Place a whole source SVG as a nested, scaled <svg>."""
    return (
        f'<svg x="{x:g}" y="{y:g}" width="{width:g}" height="{height or width:g}" '
        f'viewBox="{root.get("viewBox")}">{inner(root)}</svg>'
    )


def document(width: float, height: float, prefix: str, title: str, desc: str, body: str, font_family: str) -> str:
    """A whole SVG file."""
    return (
        f'<svg xmlns="{SVG_NS}" width="{width:g}" height="{height:g}" viewBox="0 0 {width:g} {height:g}" '
        f'role="img" aria-labelledby="{prefix}-t {prefix}-d" font-family="{escape(font_family)}">\n'
        f'  <title id="{prefix}-t">{escape(title)}</title>\n'
        f'  <desc id="{prefix}-d">{escape(desc)}</desc>\n'
        f"{body}\n</svg>\n"
    )


# Thumbnail ------------------------------------------------------------------

COVER_W, COVER_H = 800, 420  # the site's cover canvas
THUMB_RADIUS = 24  # the site's rounded cover corners, at cover scale


def thumbnail(cover_svg: str, title: str) -> str:
    """A cover with rounded corners, as the site lists it next to the title."""
    cover = ET.fromstring(cover_svg)
    cover_desc = next((e.text or "" for e in cover if tag(e) == "desc"), "").strip()
    body = (
        f'  <defs><clipPath id="pfa-c"><rect width="{COVER_W}" height="{COVER_H}" rx="{THUMB_RADIUS}"/>'
        f"</clipPath></defs>\n"
        f'  <g clip-path="url(#pfa-c)">{nested(cover, 0, 0, COVER_W, COVER_H)}</g>'
    )
    return document(COVER_W, COVER_H, "pfa", f"Cover: {title}", cover_desc or f"Cover of {title}.", body, FONT)


# Files --------------------------------------------------------------------------


def generated() -> dict[str, str]:
    """Every file this script owns in assets/projects/, by name: one per cover in assets/site/."""
    suffix = "-card.svg"
    return {
        f"{(name := cover.name.removesuffix(suffix))}.svg": thumbnail(cover.read_text(encoding="utf-8"), name)
        for cover in sorted(SOURCE.glob(f"*{suffix}"))
    }


def main() -> None:
    files = generated()
    PROJECTS.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        (PROJECTS / name).write_text(content, encoding="utf-8")
        print(f"wrote assets/projects/{name}")
    # assets/projects/ belongs to this script: drop what it no longer draws.
    for old in sorted(PROJECTS.glob("*.svg")):
        if old.name not in files:
            old.unlink()
            print(f"removed assets/projects/{old.name}")


if __name__ == "__main__":
    main()
