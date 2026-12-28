"""Build docs/handbook.html offline using Python-Markdown and Beautiful Soup 4."""

from base64 import b64encode
from html import escape
from pathlib import Path
from urllib.parse import urldefrag

from bs4 import BeautifulSoup
from markdown import markdown

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/handbook.html"
PAGES = {
    ROOT / "README.md": ("library", "Library reference"),
    ROOT / "docs/boards.md": ("boards", "ESP32-S3 setup"),
    ROOT / "docs/tutorial.md": ("tutorial", "Build Crystal Run"),
    ROOT / "docs/inside-the-vault.md": ("developer", "Inside the Vault"),
    ROOT / "docs/sunless-vault.md": ("player", "Player guide"),
    ROOT / "docs/benchmarks.md": ("benchmarks", "Benchmarks"),
}


def embed(path, mime):
    """Build an offline URL for a local screenshot or source download.

    Args:
        path: Absolute path to a project file.
        mime: Media type for the resource.

    Returns:
        A data URL containing the original file bytes.
    """
    return "data:" + mime + ";base64," + b64encode(path.read_bytes()).decode()


def chapter(path, number):
    """Render one Markdown chapter with namespaced headings and validated links.

    Args:
        path: Markdown path in PAGES.
        number: One-based chapter number.

    Returns:
        A tuple containing navigation and article HTML.
    """
    key, name = PAGES[path]
    doc = BeautifulSoup(markdown(path.read_text(encoding="utf-8"),
                        extensions=["tables", "fenced_code", "toc"]), "html.parser")
    for h in doc.find_all(["h1", "h2", "h3", "h4"]):
        h["id"] = key + "-" + h["id"]
    for img in doc.find_all("img"):
        assert img.get("alt")
        img["src"] = embed(path.parent / img["src"], "image/png")
    for link in doc.find_all("a"):
        href = link["href"]
        if href.startswith(("https://", "http://")):
            continue
        filename, anchor = urldefrag(href)
        target = (path.parent / filename).resolve() if filename else path
        if target == OUT:
            link["href"] = "#contents"
        elif target in PAGES:
            link["href"] = "#" + PAGES[target][0] + ("-" + anchor if anchor else "")
        else:
            target.relative_to(ROOT)
            link["href"] = embed(target, "application/octet-stream")
            link["download"] = target.name
            link["title"] = "Download " + target.name
    for table in doc.find_all("table"):
        table.wrap(doc.new_tag("div", attrs={"class": "scroll"}))
    entries = "".join(f'<a href="#{h["id"]}">{escape(h.get_text())}</a>' for h in doc.find_all("h2"))
    nav = f'<a class="chapter" href="#{key}"><b>{number:02}</b>{name}</a>{entries}'
    return nav, f'<article id="{key}"><small>{number:02} / {name}</small>{doc}</article>'


def build():
    """Write the portable handbook and reject missing internal destinations."""
    nav, chapters = zip(*(chapter(p, i) for i, p in enumerate(PAGES, 1)))
    template = (ROOT / "tools/handbook_template.html").read_text(encoding="utf-8")
    page = template.replace("<!--NAV-->", "".join(nav)).replace("<!--CHAPTERS-->", "".join(chapters))
    doc = BeautifulSoup(page, "html.parser")
    ids = [tag["id"] for tag in doc.select("[id]")]
    assert len(ids) == len(set(ids))
    for link in doc.select('a[href^="#"]'):
        assert link["href"][1:] in ids, link
    OUT.write_text(page, encoding="utf-8")
    print(f"{len(chapters)} chapters, {len(doc.find_all('img'))} images, {len(ids)} destinations")


if __name__ == "__main__":
    build()
