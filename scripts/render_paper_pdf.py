"""Render ``paper/main.tex`` to a PDF without a TeX distribution.

Usage:
    python scripts/render_paper_pdf.py --paper paper --out paper/main.pdf

The canonical build is ``pdflatex main.tex`` twice (see ``paper/README.md``).  This
script exists for machines that have no TeX installed: it reads the same
``main.tex``, inlines the generated tables, swaps the vector figures for their PNG
twins, lets pandoc parse LaTeX into HTML5 (MathML for the inline math) and prints
that with a headless Chrome/Edge.  Layout is therefore the browser's, not
LaTeX's: rotated header cells are flattened, ``[t]`` placement floats are ignored
and there are no page numbers.  Use it to inspect the prose and the artifacts, not
to produce the camera-ready PDF.
"""
import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

STYLE = """
@page { size: A4; margin: 1in; }
html { font-size: 11pt; }
body {
  font-family: "Latin Modern Roman", Georgia, "Times New Roman", serif;
  line-height: 1.32; text-align: justify; hyphens: auto; margin: 0;
}
header#title-block-header { text-align: center; margin-bottom: 1.4em; }
h1.title { font-size: 1.5em; font-weight: normal; margin: 0 0 .5em; }
p.author { margin: 0; }
div.abstract { margin: 0 2.4em 1.8em; font-size: .96em; }
div.abstract-title { font-weight: bold; text-align: center; margin-bottom: .35em; }
h1 { font-size: 1.12em; margin: 1.4em 0 .5em; }
h4 { font-size: 1em; font-weight: bold; margin: 1.1em 0 .2em; }
h1, h4 { page-break-after: avoid; break-after: avoid; }
.header-section-number { margin-right: .5em; }
p { margin: 0 0 .35em; }
ul, ol { margin: .3em 0 .7em; padding-left: 1.6em; }
li { margin-bottom: .2em; }
code, pre, tt { font-family: "DejaVu Sans Mono", Consolas, monospace; font-size: .88em; }
pre { font-size: .82em; background: #f6f6f6; padding: .5em .7em; page-break-inside: avoid; }
figure { margin: 1.2em auto; text-align: center; page-break-inside: avoid; break-inside: avoid; }
figure img { max-width: 100%; height: auto; }
figcaption { font-size: .88em; text-align: justify; margin-top: .6em; }
table {
  margin: 1em auto; border-collapse: collapse; font-size: .78em;
  page-break-inside: avoid; break-inside: avoid;
}
thead tr { border-top: 1.2px solid #000; border-bottom: .8px solid #000; }
tbody tr:last-child { border-bottom: 1.2px solid #000; }
th, td { padding: .2em .5em; vertical-align: top; }
table caption { caption-side: top; font-size: .88em; text-align: justify; margin-bottom: .5em; }
table col { width: auto !important; }
math { font-size: 1em; }
"""


def find_pandoc(explicit=None):
    for candidate in (explicit, shutil.which("pandoc")):
        if candidate and Path(candidate).exists():
            return str(candidate)
    raise SystemExit("pandoc not found; pass --pandoc <path>")


def find_browser(explicit=None):
    candidates = [explicit, shutil.which("chrome"), shutil.which("msedge"),
                  shutil.which("google-chrome"), shutil.which("chromium"),
                  r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                  r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
                  r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                  r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
                  "/usr/bin/google-chrome", "/usr/bin/chromium",
                  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return str(candidate)
    raise SystemExit("no Chrome/Edge found; pass --chrome <path>")


def _section_numbers(text):
    """Offsets of every ``\\section{`` mapped to the number LaTeX prints for it."""
    appendix_at = text.find("\\appendix")
    numbers, sections, letters = [], 0, 0
    for match in re.finditer(r"\\section\{", text):
        if appendix_at != -1 and match.start() > appendix_at:
            numbers.append((match.start(), chr(ord("A") + letters)))
            letters += 1
        else:
            sections += 1
            numbers.append((match.start(), str(sections)))
    return numbers


def resolve_paragraph_refs(text):
    """``\\paragraph`` is unnumbered, so ``\\ref`` to a label under it yields the section."""
    sections = _section_numbers(text)

    def section_at(position):
        number = "0"
        for start, label in sections:
            if start < position:
                number = label
            else:
                break
        return number

    for match in re.finditer(r"\\paragraph\{(?:[^{}]|\{[^{}]*\})*\}\s*\\label\{([^}]+)\}",
                             text):
        label = match.group(1)
        text = text.replace(f"\\ref{{{label}}}", section_at(match.start()))
        text = text.replace(f"\\label{{{label}}}", "")
    return text


def flatten_tex(paper_dir):
    """Return main.tex with tables inlined, figures pointable and macros removed."""
    text = (paper_dir / "main.tex").read_text(encoding="utf-8")
    tables_dir = paper_dir.parent / "results" / "tables"

    text = re.sub(r"\\input\{\\tabdir/([^}]+)\}",
                  lambda match: (tables_dir / match.group(1)).read_text(encoding="utf-8"),
                  text)
    text = re.sub(r"\\includegraphics(\[[^\]]*\])?\{([^}]+)\.pdf\}",
                  r"\\includegraphics\1{figures/\2.png}", text)
    text = re.sub(r"\\rotatebox\{[^}]*\}", "", text)
    for pattern in (r"\\usepackage(\[[^\]]*\])?\{[^}]*\}\n",
                    r"\\graphicspath\{.*\}\n",
                    r"\\newcommand\{.*\}\n"):
        text = re.sub(pattern, "", text)

    appendix_labels = []
    if "\\appendix" in text:
        head, tail = text.split("\\appendix", 1)
        text = head + tail
        appendix_labels = re.findall(r"\\section\{[^}]*\}\s*\\label\{([^}]+)\}", tail)
    return resolve_paragraph_refs(text), appendix_labels


def unnumber_paragraphs(html):
    """pandoc numbers every level; LaTeX leaves ``\\paragraph`` unnumbered."""
    html = re.sub(r"<h4 data-number=\"[^\"]*\"", "<h4", html)
    return re.sub(r'(<h4[^>]*>)\s*<span class="header-section-number">[^<]*</span>',
                  r"\1", html)


def letter_appendix(html, labels):
    """pandoc numbers the appendix like any other section; letter it instead."""
    for index, label in enumerate(labels):
        number = chr(ord("A") + index)
        pattern = (r'(<h1[^>]*data-number=")\d+("[^>]*id="' + re.escape(label) +
                   r'"><span class="header-section-number">)\d+(</span>)')
        html = re.sub(pattern,
                      lambda match: (match.group(1) + number + match.group(2) + number +
                                     match.group(3)), html)
    return html


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--paper", default=str(ROOT / "paper"),
                        help="directory holding main.tex")
    parser.add_argument("--out", default=None, help="output PDF (default <paper>/main.pdf)")
    parser.add_argument("--pandoc", default=None, help="path to pandoc")
    parser.add_argument("--chrome", default=None, help="path to Chrome or Edge")
    parser.add_argument("--keep-html", action="store_true",
                        help="keep the intermediate HTML next to the PDF")
    args = parser.parse_args()

    paper_dir = Path(args.paper).resolve()
    out = Path(args.out).resolve() if args.out else paper_dir / "main.pdf"
    pandoc = find_pandoc(args.pandoc)
    browser = find_browser(args.chrome)
    source, appendix_labels = flatten_tex(paper_dir)

    with tempfile.TemporaryDirectory(prefix="repair-agent-paper-") as tmp:
        build = Path(tmp)
        (build / "figures").mkdir()
        for png in sorted((paper_dir.parent / "results" / "figures").glob("*.png")):
            shutil.copyfile(png, build / "figures" / png.name)
        (build / "main.tex").write_text(source, encoding="utf-8")
        (build / "style.css").write_text(STYLE, encoding="utf-8")

        result = subprocess.run(
            [pandoc, "main.tex", "-f", "latex", "-t", "html5", "--mathml", "--standalone",
             "--embed-resources", "--number-sections",
             "--css", "style.css", "-o", "main.html"],
            cwd=build, capture_output=True, text=True)
        if result.returncode != 0:
            sys.stderr.write(result.stderr)
            raise SystemExit("pandoc failed")
        if result.stderr.strip():
            sys.stdout.write(result.stderr)

        html = letter_appendix(unnumber_paragraphs(
            (build / "main.html").read_text(encoding="utf-8")), appendix_labels)
        (build / "main.html").write_text(html, encoding="utf-8")

        draft = build / "main.pdf"
        print_args = ["--headless=new", "--disable-gpu", "--no-sandbox",
                      "--no-pdf-header-footer", "--run-all-compositor-stages-before-draw",
                      "--virtual-time-budget=10000",
                      f"--user-data-dir={build / 'profile'}",
                      f"--print-to-pdf={draft}", (build / "main.html").as_uri()]
        result = subprocess.run([browser] + print_args, cwd=build,
                                capture_output=True, text=True)
        if result.returncode != 0 or not draft.exists():
            sys.stderr.write(result.stderr)
            raise SystemExit("headless print failed")
        shutil.copyfile(draft, out)
        if args.keep_html:
            shutil.copyfile(build / "main.html", out.with_suffix(".html"))

    print(f"{out} ({out.stat().st_size / 1024:.0f} KiB)")


if __name__ == "__main__":
    main()
