import shutil
import subprocess
import sys
from pathlib import Path

from markdown_it import MarkdownIt

DOSSIER = Path(__file__).resolve().parent
NAVIGATEURS = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "chromium", "google-chrome", "chrome",
]

STYLE = """
@page { size: A4; margin: 2cm 2cm 2cm 2cm; }
body { font-family: "Segoe UI", Arial, sans-serif; font-size: 10.5pt; line-height: 1.45; color: #222; }
h1 { font-size: 20pt; color: #0b3d6e; margin-bottom: 4pt; }
h2 { font-size: 14pt; color: #0b3d6e; border-bottom: 1px solid #0b3d6e; margin-top: 20pt; page-break-after: avoid; }
h3 { font-size: 11.5pt; color: #0b3d6e; margin-top: 12pt; page-break-after: avoid; }
table { border-collapse: collapse; width: 100%; margin: 8pt 0; font-size: 9.5pt; page-break-inside: avoid; }
th, td { border: 1px solid #bbb; padding: 3pt 6pt; text-align: left; vertical-align: top; }
th { background: #e8eef5; }
code { font-family: Consolas, monospace; font-size: 9pt; background: #f3f3f3; padding: 0 2px; }
img { max-width: 100%; display: block; margin: 8pt auto 2pt auto; }
blockquote { border-left: 3px solid #c0392b; background: #fbeeee; margin: 8pt 0; padding: 4pt 10pt; }
em { color: #555; }
"""


def trouver_navigateur():
    for nom in NAVIGATEURS:
        if Path(nom).exists() or shutil.which(nom):
            return nom
    sys.exit("aucun navigateur Chrome ou Edge trouve pour imprimer le PDF")


def main():
    source = DOSSIER / "rapport.md"
    html = MarkdownIt("commonmark").enable("table").render(source.read_text(encoding="utf-8"))
    page = DOSSIER / "rapport.html"
    page.write_text(f"<!DOCTYPE html><html lang='fr'><head><meta charset='utf-8'>"
                    f"<style>{STYLE}</style></head><body>{html}</body></html>", encoding="utf-8")
    sortie = DOSSIER / "rapport.pdf"
    subprocess.run([trouver_navigateur(), "--headless", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={sortie}", page.as_uri()], check=True, capture_output=True)
    page.unlink()
    print(f"PDF ecrit : {sortie}")


if __name__ == "__main__":
    main()
