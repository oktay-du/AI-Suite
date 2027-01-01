"""Build local Kiwix and Readest samples from the built-in Suite demo only."""

import runpy
import zipfile
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FOLDER = ROOT.parent / "AI-Suite-runtime" / "apps" / "demo"


def build():
    from libzim.writer import Creator, Hint, Item, StringProvider

    notes = runpy.run_path(str(ROOT / "Start-Portable.py"))["DEMO"]
    body = "".join(
        f"<h2>{escape(Path(name).stem)}</h2><p>{escape(text)}</p>"
        for name, text in notes.items()
    )
    html = (
        '<html xmlns="http://www.w3.org/1999/xhtml" lang="en"><head><title>Sample archive</title></head><body>'
        + body
        + "</body></html>"
    )
    FOLDER.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(FOLDER / "Sample.epub", "w") as book:
        book.writestr("mimetype", "application/epub+zip")
        book.writestr(
            "META-INF/container.xml",
            """<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
        <rootfiles><rootfile full-path="book.opf" media-type="application/oebps-package+xml"/></rootfiles></container>""",
        )
        book.writestr(
            "book.opf",
            """<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id">
        <metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="id">urn:uuid:2794e4cf-54c9-43d6-b524-33d3d32daa30</dc:identifier>
        <dc:title>Sample archive</dc:title><dc:language>en</dc:language><meta property="dcterms:modified">2026-12-28T00:00:00Z</meta></metadata>
        <manifest><item id="book" href="book.xhtml" media-type="application/xhtml+xml"/>
        <item id="nav" href="nav.xhtml" properties="nav" media-type="application/xhtml+xml"/></manifest>
        <spine><itemref idref="book"/></spine></package>""",
        )
        book.writestr(
            "nav.xhtml",
            """<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">
        <head><title>Contents</title></head><body><nav epub:type="toc"><ol><li><a href="book.xhtml">Sample archive</a></li></ol></nav></body></html>""",
        )
        book.writestr("book.xhtml", html)

    class Article(Item):
        def get_path(self):
            return "archiv"

        def get_title(self):
            return "Sample archive"

        def get_mimetype(self):
            return "text/html"

        def get_contentprovider(self):
            return StringProvider(html)

        def get_hints(self):
            return {Hint.FRONT_ARTICLE: True}

    with Creator(str(FOLDER / "Sample.zim")).config_indexing(True, "eng") as writer:
        writer.add_item(Article())
        writer.set_mainpath("archiv")
        for k, v in {
            "Title": "Sample archive",
            "Language": "eng",
            "Creator": "AI Suite",
            "Name": "ai-suite-demo",
            "Description": "TestNotes",
            "Date": "2026-12-28",
        }.items():
            writer.add_metadata(k, v)


if __name__ == "__main__":
    build()
