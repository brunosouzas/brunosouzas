"""The README images must render on GitHub, which shows them through <img>."""

import hashlib
import html
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import build_assets as ba  # noqa: E402

COVER = (ba.SOURCE / "stackledger-card.svg").read_text(encoding="utf-8")  # any cover of the site
FONT_FACE = "@font-face{font-family:'IBM Plex Sans';font-weight:550 799;src:url(data:font/ttf;base64,AAEAAA==) format('truetype')}"
SVG = "{http://www.w3.org/2000/svg}"
ARTICLES = ba.ROOT / "assets" / "articles"
DESIGN_SYSTEM = ba.ROOT / "assets" / "design-system"  # the header and the link icons, as the design system's cover command writes them
README = (ba.ROOT / "README.md").read_text(encoding="utf-8")
SLOGAN = ["Code that runs", "for the problem", "you have."]
FIND_ME = README[README.index("### Find me"):]
FIND_ME = FIND_ME[: (FIND_ME.find("\n#", 1) + 1) or None]  # up to the next heading, if one is ever added
# The Find me row, in order: where each icon links, its file stem in assets/design-system/ and its accessible name.
FIND_ME_LINKS = [
    ("https://brunosouzas.com/", "link-brunosouzas", "brunosouzas.com"),
    ("https://www.linkedin.com/in/brunosouzas", "link-linkedin", "LinkedIn"),
    ("mailto:brunosouzas@gmail.com", "link-email", "Email"),
]
# SHA-256 of each file in assets/design-system/ as @brunosouzas/signwright@0.26.0's cover command writes it
# (the refresh command in AGENTS.md). CI never rebuilds these files, so this pin is what proves they are the
# package's output, unedited. A refresh to a new pinned version updates these hashes in the same change.
DESIGN_SYSTEM_SHA256 = {
    "header.svg": "9e933219fee421c31f9c584741bd09de93f38dc72cf6e354c1243f59569fd51c",
    "header-dark.svg": "e8b2067ee51368696a0dce50e1b9444c740ac5eeafd804b7416a7ead0352a787",
    "link-brunosouzas.svg": "f0b68b182f9eaaca08a9d5825c187080fd180ec35684b57f4e832d39b5c00677",
    "link-brunosouzas-dark.svg": "9ca2c90bbc788e654ebd2cc1157b953e64e7c809011b694d028b208f36710eae",
    "link-linkedin.svg": "0843962c66526ba98b8f837cda4b0232a78816e18a2ed4ce10749970168b83b0",
    "link-linkedin-dark.svg": "005c35575003816ac60eb9798025051c948ad27245e27e0a6aa3c55ce20a2639",
    "link-email.svg": "a2a9819f923e6f1719c302f0020feced989df405b4aedd28791ce01d1101b596",
    "link-email-dark.svg": "6c14cb2dddd3d04c88dcab003eda7596050828f0be08d3499deea1477ca5b528",
}
# The brand symbol's own shapes in the `brunosouzas` link icon: the b, whose stem and bowl are one path, and the moon
# at the end of its line, both in ink. The `website` globe has neither.
B_SYMBOL = ('d="M5.5 8.556 V20.8 A9.9 9.9 0 1 0 10.5 12.198 V8.556 A4.85 4.85 0 0 1 5.5 8.556 Z',
            '<circle cx="8" cy="4.4" r="3.35" fill="#121212"/>')


def files_in(folder: Path) -> set[str]:
    """The names in a folder, without dotfiles: a Finder .DS_Store must not fail the run on a Mac."""
    return {p.name for p in folder.iterdir() if not p.name.startswith(".")}


def thumbnails() -> dict[str, str]:
    return {"thumbnail": ba.thumbnail(COVER, "Spec-driven development in practice")}


class Problems(unittest.TestCase):
    def test_accepts_a_plain_drawing(self):
        self.assertEqual(ba.problems('<svg><rect fill="#fff"/></svg>'), [])

    def test_names_each_construct_that_would_not_render(self):
        for svg in (
            '<svg><use href="#a"/></svg>',
            "<svg><style>rect{}</style></svg>",
            "<svg><script>x()</script></svg>",
            '<svg><image x="0"/></svg>',
            "<svg><foreignObject/></svg>",
            '<svg><rect fill="currentColor"/></svg>',
            '<svg><rect filter="url(#b)"/></svg>',
            "<svg><linearGradient/></svg>",
            '<svg><rect style="fill:red"/></svg>',
            "<svg><style>@font-face{src:url(https://example.com/a.ttf)}</style></svg>",
            "<svg><style>@import url(data:font/ttf;base64,AA==);</style></svg>",
            f"<svg><style>{FONT_FACE}rect{{fill:red}}</style></svg>",
            "<svg><style>@font-face{font-family:x}</style></svg>",
            '<svg><rect fill="url(https://example.com/p)"/></svg>',
        ):
            with self.subTest(svg=svg):
                self.assertTrue(ba.problems(svg))


    def test_refuses_a_remote_font_beside_an_embedded_one(self):
        embedded = "url(data:font/ttf;base64,AA==)"
        for remote in ("URL(https://e.com/a.ttf)", "Url( 'https://e.com/a.ttf' )", "url(//e.com/a.ttf)"):
            with self.subTest(remote=remote):
                svg = f"<svg><style>@font-face{{font-family:x;src:{embedded},{remote}}}</style></svg>"
                self.assertIn("a <style> block other than embedded @font-face fonts", ba.problems(svg))
                self.assertIn("an external url()", ba.problems(svg))

    def test_refuses_a_css_escape_in_a_style(self):
        svg = "<svg><style>@font-face{src:url(data:font/ttf;base64,AA==),u\\72l(https://e.com/a.ttf)}</style></svg>"
        self.assertIn("a CSS escape", ba.problems(svg))
        self.assertIn("a <style> block other than embedded @font-face fonts", ba.problems(svg))

    def test_refuses_an_external_url_in_any_case_outside_a_style(self):
        for value in ("URL(https://e.com/p)", "url( //e.com/p)", "url(data:image/png;base64,AA==)"):
            with self.subTest(value=value):
                self.assertEqual(ba.problems(f'<svg><rect fill="{value}"/></svg>'), ["an external url()"])

    def test_accepts_a_fragment_url_in_any_spacing_and_case(self):
        for value in ("url(#a)", "url( #a)", "URL('#a')"):
            with self.subTest(value=value):
                self.assertEqual(ba.problems(f'<svg><rect clip-path="{value}"/></svg>'), [])

    def test_sees_through_spacing_prefixes_and_quotes(self):
        for svg, what in (
            ('<svg><use href ="https://e.com/a"/></svg>', "an external or internal link"),
            ('<svg xmlns:x="http://www.w3.org/1999/xlink"><use x:href="#a"/></svg>', "an external or internal link"),
            ('<svg xmlns:s="http://www.w3.org/2000/svg"><s:script>x()</s:script></svg>', "a <script>"),
            ('<svg xmlns:s="urn:x"><s:foreignObject/></svg>', "an embedded image or object"),
            ('<svg onload="x()"><rect/></svg>', "an event handler"),
            ("<svg><rect onClick='x()'/></svg>", "an event handler"),
            ("<svg><rect style='fill:red'/></svg>", "inline CSS"),
            ('<?xml-stylesheet href="https://e.com/a.css"?><svg/>', "an external or internal link"),
        ):
            with self.subTest(svg=svg):
                self.assertIn(what, ba.problems(svg))

    def test_refuses_markup_that_does_not_parse(self):
        self.assertEqual(ba.problems("<svg><s:script>x()</s:script></svg>"), ["not well-formed XML"])

    def test_accepts_fonts_embedded_as_the_design_system_writes_them(self):
        # The site's covers carry a per-image subset of IBM Plex (design system ADR 0008).
        self.assertEqual(ba.problems(f'<svg><style>{FONT_FACE}</style><rect clip-path="url(#c)"/></svg>'), [])


class GeneratedSvgs(unittest.TestCase):
    def setUp(self):
        committed = {
            f"{folder.name}/{p.name}": p.read_text(encoding="utf-8")
            for folder in (ARTICLES, DESIGN_SYSTEM)
            for p in folder.glob("*.svg")
        }
        self.files = {**ba.generated(), **thumbnails(), **committed}

    def test_every_readme_image_exists(self):
        referenced = set(re.findall(r'(?:src|srcset)="(assets/[^"]+\.svg)"', README))
        self.assertTrue(referenced)
        self.assertEqual({p for p in referenced if not (ba.ROOT / p).is_file()}, set())

    def test_every_committed_card_is_shown(self):
        referenced = set(re.findall(r'(?:src|srcset)="assets/articles/([^"]+\.svg)"', README))
        self.assertEqual({p.name for p in ARTICLES.glob("*.svg")}, referenced)

    def test_projects_are_exactly_what_the_script_draws_and_the_readme_shows(self):
        shown = re.findall(r'src="assets/projects/([^"]+\.svg)"', README)
        self.assertEqual(shown, ["stackledger.svg", "signwright.svg"])
        self.assertEqual(files_in(ba.PROJECTS), set(shown))
        self.assertEqual(set(ba.generated()), set(shown))

    def test_site_copies_are_only_what_the_script_reads(self):
        self.assertEqual(files_in(ba.SOURCE), {name.replace(".svg", "-card.svg") for name in ba.generated()})

    def test_assets_hold_no_loose_file(self):
        self.assertEqual(files_in(ba.ROOT / "assets"), {"articles", "design-system", "projects", "site"})

    def test_header_has_a_drawing_per_theme_and_is_not_a_link(self):
        self.assertTrue(README.startswith(
            '<picture><source media="(prefers-color-scheme: dark)" srcset="assets/design-system/header-dark.svg">'
            '<img src="assets/design-system/header.svg"'
        ))
        for name in ("header.svg", "header-dark.svg"):
            with self.subTest(name):
                root = ET.parse(DESIGN_SYSTEM / name).getroot()
                self.assertEqual(root.get("viewBox"), "0 0 1200 420")
                self.assertEqual([t.text for t in root.iter(f"{SVG}text")], SLOGAN)

    def test_header_alt_carries_the_name_and_the_slogan(self):
        alt = re.search(r'<img src="assets/design-system/header\.svg"[^>]* alt="([^"]+)"', README)
        assert alt is not None
        self.assertEqual(html.unescape(alt.group(1)), f'Bruno Souza, brunosouzas.com: "{" ".join(SLOGAN)}"')

    def test_parse_as_xml(self):
        for name, svg in self.files.items():
            with self.subTest(name):
                ET.fromstring(svg)

    def test_are_self_contained(self):
        for name, svg in self.files.items():
            with self.subTest(name):
                self.assertEqual(ba.problems(svg), [])

    def test_are_accessible(self):
        for name, svg in self.files.items():
            with self.subTest(name):
                root = ET.fromstring(svg)
                self.assertEqual(root.get("role"), "img")
                ids = root.get("aria-labelledby", "").split()
                self.assertEqual(len(ids), 2)
                title, desc = root.find(f"{SVG}title"), root.find(f"{SVG}desc")
                assert title is not None and desc is not None
                self.assertEqual([title.get("id"), desc.get("id")], ids)
                self.assertTrue(title.text and desc.text)

    def test_thumbnail_is_the_cover_with_rounded_corners(self):
        root = ET.fromstring(thumbnails()["thumbnail"])
        self.assertEqual(root.get("viewBox"), "0 0 800 420")
        title, desc = root.find(f"{SVG}title"), root.find(f"{SVG}desc")
        assert title is not None and desc is not None and desc.text
        self.assertEqual(title.text, "Cover: Spec-driven development in practice")
        self.assertTrue(desc.text.startswith("Illustration."))  # the cover's own description
        clip = root.find(f"{SVG}defs/{SVG}clipPath/{SVG}rect")
        assert clip is not None
        self.assertEqual(clip.get("rx"), str(ba.THUMB_RADIUS))
        self.assertEqual(len(list(root.iter(f"{SVG}svg"))), 2)  # the frame and the nested cover

    def test_match_the_committed_files(self):
        for name, svg in ba.generated().items():
            with self.subTest(name):
                self.assertEqual((ba.PROJECTS / name).read_text(encoding="utf-8"), svg)


class Tenavu(unittest.TestCase):
    """The tenavu section shows the organization's own banner. Only the markup here is checked: nothing sees a
    file renamed in tenavu/.github."""

    def test_is_the_organization_banner_linked_to_its_site(self):
        raw = "https://raw.githubusercontent.com/tenavu/.github/main/brand/svg"
        self.assertIn(
            '### tenavu\n\n<a href="https://tenavu.com/"><picture><source media="(prefers-color-scheme: dark)" '
            f'srcset="{raw}/banner-dark.svg"><img src="{raw}/banner-light.svg" width="100%" '
            'alt="tenavu: open-source building blocks for Mule 4"></picture></a>\n',
            README,
        )

    def test_links_the_page_of_each_product(self):
        section = README[README.index("### tenavu"): README.index("### Find me")]
        self.assertEqual(
            re.findall(r"https://tenavu\.com/([a-z]*)", section), ["", "logger", "errors", "audit", "skills", "tools", ""]
        )


class FindMe(unittest.TestCase):
    """The Find me section is a row of icon-only links: the design system's link icons, named by their alt."""

    def anchors(self) -> list[str]:
        return re.findall(r"<a [^>]*>.*?</a>", FIND_ME)

    def test_is_one_icon_only_link_per_destination_in_order(self):
        anchors = self.anchors()
        self.assertEqual(len(anchors), len(FIND_ME_LINKS))
        for anchor, (href, stem, name) in zip(anchors, FIND_ME_LINKS):
            with self.subTest(name):
                self.assertEqual(
                    anchor,
                    f'<a href="{href}"><picture><source media="(prefers-color-scheme: dark)" '
                    f'srcset="assets/design-system/{stem}-dark.svg"><img src="assets/design-system/{stem}.svg" '
                    f'height="44" alt="{name}"></picture></a>',
                )

    def test_shows_no_words_and_no_tooltip(self):
        self.assertEqual(re.sub(r"<[^>]+>|\s+", "", FIND_ME[len("### Find me"):]), "")  # only the icons, no visible text
        self.assertNotRegex(FIND_ME, r"\btitle\s*=")

    def test_every_design_system_copy_is_shown(self):
        referenced = set(re.findall(r'(?:src|srcset)="assets/design-system/([^"]+\.svg)"', README))
        self.assertEqual(files_in(DESIGN_SYSTEM), referenced)

    def test_icons_are_the_design_system_link_icons(self):
        for _, stem, name in FIND_ME_LINKS:
            for suffix in ("", "-dark"):
                with self.subTest(f"{stem}{suffix}"):
                    root = ET.parse(DESIGN_SYSTEM / f"{stem}{suffix}.svg").getroot()
                    self.assertEqual((root.get("width"), root.get("height"), root.get("viewBox")), ("46", "46", "0 0 46 46"))
                    title = root.find(f"{SVG}title")
                    assert title is not None
                    self.assertEqual(title.text, name)
                    self.assertEqual(title.get("id"), f"{stem}{suffix}-title")  # the spec id, one per file

    def test_icons_are_the_package_output_unedited(self):
        self.assertEqual(files_in(DESIGN_SYSTEM), set(DESIGN_SYSTEM_SHA256))
        for name, digest in DESIGN_SYSTEM_SHA256.items():
            with self.subTest(name):
                self.assertEqual(hashlib.sha256((DESIGN_SYSTEM / name).read_bytes()).hexdigest(), digest)

    def test_site_icon_is_the_b_never_the_globe(self):
        for suffix in ("", "-dark"):  # the symbol keeps its light colours on both surfaces
            with self.subTest(suffix or "light"):
                svg = (DESIGN_SYSTEM / f"link-brunosouzas{suffix}.svg").read_text(encoding="utf-8")
                for shape in B_SYMBOL:
                    self.assertIn(shape, svg)
                self.assertNotIn("<ellipse", svg)  # the globe's meridian


if __name__ == "__main__":
    unittest.main()
