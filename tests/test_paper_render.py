"""The PDF renderer is a fallback, so its LaTeX preprocessing has to be pinned.

``scripts/render_paper_pdf.py`` renumbers, inlines and rewrites the manuscript before
pandoc sees it.  These tests cover those rewrites; none of them needs pandoc or a
browser to run.
"""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load_renderer():
    spec = importlib.util.spec_from_file_location(
        "render_paper_pdf", ROOT / "scripts" / "render_paper_pdf.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


render = _load_renderer()


def test_paragraph_labels_resolve_to_the_enclosing_section():
    text = ("\\section{Setup}\n\\label{sec:setup}\n"
            "\\paragraph{Gate.}\n\\label{sec:provenance}\nBody.\n"
            "\\section{Results}\nSee \\S\\ref{sec:provenance}.\n")
    resolved = render.resolve_paragraph_refs(text)
    assert "\\label{sec:provenance}" not in resolved
    assert "See \\S1." in resolved


def test_appendix_sections_are_lettered():
    numbers = render._section_numbers(
        "\\section{A}\n\\section{B}\n\\appendix\n\\section{C}\n\\section{D}\n")
    assert [label for _, label in numbers] == ["1", "2", "A", "B"]


def test_unnumber_paragraphs_drops_only_h4_numbers():
    html = ('<h1 data-number="2" id="setup"><span class="header-section-number">2</span>'
            ' Setup</h1>\n<h4 data-number="2.0.0.1" id="gate."><span '
            'class="header-section-number">2.0.0.1</span> Gate.</h4>')
    out = render.unnumber_paragraphs(html)
    assert 'data-number="2" id="setup"' in out
    assert '<span class="header-section-number">2</span> Setup' in out
    assert 'data-number' not in out.split("Gate.")[0].split("<h4")[1]
    assert "2.0.0.1" not in out


def test_letter_appendix_renumbers_the_appendix_heading():
    html = '<h1 data-number="9" id="sec:pilot"><span class="header-section-number">9</span>'
    out = render.letter_appendix(html, ["sec:pilot"])
    assert 'data-number="A"' in out and 'header-section-number">A<' in out


def test_flatten_tex_inlines_tables_and_points_at_png_figures():
    text, appendix_labels = render.flatten_tex(ROOT / "paper")
    assert "\\begin{tabular}" in text          # results/tables/*.tex was inlined
    assert "\\tabdir" not in text
    assert "\\rotatebox" not in text          # flattened for the browser
    assert "\\usepackage" not in text and "\\graphicspath" not in text
    assert ".pdf}" not in text                # figures now end in .png
    assert "figures/fig_success_bars.png" in text
    assert appendix_labels == ["sec:pilot"]
