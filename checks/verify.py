"""Проверка связей комплекта. Запуск: python checks/verify.py [--html]."""
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from shutil import copytree
from sys import argv
from urllib.parse import unquote, urlsplit
import re

root = Path(__file__).resolve().parents[1]
docs = sorted((root / "docs").glob("*.adoc"))
files = [root / "README.adoc", *docs]
marker = re.compile(r'\[\[([\w-]+)\]\]')
by_file = {p: p.read_text(encoding="utf-8") for p in files}
anchors = {p: marker.findall(s) for p, s in by_file.items()}
errors = []
counts = Counter(a for group in anchors.values() for a in group)
required = {"br-01", "ur-01", "fr-01", "fr-02", "fr-03", "bp-01",
            "nfr-01", "nfr-02", "limit-c-01", "if-01", "target-process"}
if set(counts) != required or any(n != 1 for n in counts.values()):
    errors.append("Отсутствуют или повторяются коды и якоря: " + repr(counts))
refs = 0
for p, source in by_file.items():
    for name in re.findall(r'include::([^\[]+)\[', source):
        if not (p.parent / name).is_file():
            errors.append(f"{p.name}: отсутствует {name}")
        refs += 1
    for kind, address in re.findall(r'(link|xref):([^\[]+)\[', source):
        target, _, anchor = address.partition("#")
        resolved = (p.parent / target).resolve()
        if not resolved.is_file() or (anchor and anchor not in anchors.get(resolved, ())):
            errors.append(f"{p.name}: битая ссылка {address}")
        refs += 1
    for anchor in re.findall(r'<<([\w-]+)(?:,[^>]+)?>>', source):
        if anchor not in anchors[p]:
            errors.append(f"{p.name}: нет якоря {anchor}")
        refs += 1
    for name in re.findall(r'image::([^\[]+)\[', source):
        if not (root / "docs/images" / name).is_file():
            errors.append(f"{p.name}: нет рисунка {name}")
        refs += 1
print(f"Исходники: {len(counts)} уникальных якорей, {refs} ссылок и включений.")

class HtmlCheck(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.href = []
        self.images = []
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get("id"):
            self.ids.add(attrs["id"])
        if tag == "a" and "href" in attrs:
            self.href.append(attrs["href"])
        if tag == "img" and "src" in attrs:
            self.images.append(attrs["src"])

if "--html" in argv:
    output = root / "build"
    copytree(root / "docs/images", output / "images", dirs_exist_ok=True)
    html = HtmlCheck()
    html.feed((output / "index.html").read_text(encoding="utf-8"))
    if not required <= html.ids:
        errors.append("HTML: отсутствуют якоря " + repr(required - html.ids))
    for href in html.href:
        dest = urlsplit(href)
        if dest.scheme or dest.netloc:
            continue
        if (dest.path and not (output / unquote(dest.path)).is_file()) or (
              not dest.path and dest.fragment and unquote(dest.fragment) not in html.ids):
            errors.append(f"HTML: битая ссылка {href}")
    if not html.images or any(not (output / unquote(p)).is_file() for p in html.images):
        errors.append("HTML: не загружен рисунок")
    print(f"HTML: {len(html.href)} ссылок, {len(html.images)} изображение.")
if errors:
    raise SystemExit("\n".join(errors))
print("Ошибок нет.")
