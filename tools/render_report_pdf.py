"""
Developer tool, not part of the package: render the report JSON pages into one PDF.
Every title, note and table is written by pandas DataFrame.to_latex(); the only other
LaTeX is the document skeleton pdflatex needs.

Usage:  python tools/render_report_pdf.py [page.json ...]
With no arguments it reads report/*.json and writes report/lcca_report.pdf.
With arguments it writes lcca_report.pdf next to the first JSON file.

Needs: pdflatex on PATH (MiKTeX, TeX Live or MacTeX) with the geometry, booktabs,
longtable and fancyhdr packages, and pandas with jinja2.
"""
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
import pandas as pd

TEXT_WIDTH = "p{38cm}"  # one-cell text tables (titles and notes) wrap at this width
LIST_WIDTH = "p{11cm}"  # columns holding lists (e.g. timeline activities) wrap at this width

# Keys whose readable name is not just the key in title case, and one-word keys
NAMES = {"periodic_maintenance": "Routine Maintenance", "reconstruction": "Reconstruction", "demolition": "Demolition"}
SNAKE = re.compile(r"^[a-z][a-z0-9]*(_[a-z0-9]+)+$")


def label(v):
    """A snake_case key as 'Readable Name (key)'; anything else unchanged."""
    if isinstance(v, str) and (SNAKE.match(v) or v in NAMES):
        return f"{NAMES.get(v, v.replace('_', ' ').title())} ({v})"
    return v


PREAMBLE = (
    "\\documentclass[10pt,a3paper,landscape]{article}\n"
    "\\usepackage[margin=1.5cm]{geometry}\n"
    "\\usepackage[T1]{fontenc}\n"
    "\\usepackage{booktabs}\n"
    "\\usepackage{longtable}\n"
    "\\usepackage{fancyhdr}\n"
    "\\pagestyle{fancy}\n"
    "\\fancyhf{}\n"
    "\\renewcommand{\\headrulewidth}{0pt}\n"
    # LaTeX has no clock time, so Python writes the date and time of the run
    "\\fancyfoot[L]{Generated: {generated}}\n"
    "\\fancyfoot[R]{Page \\thepage}\n"
    "\\begin{document}\n"
)


def text_table(heading, text):
    """A heading with a paragraph of text under it, as a one-cell table."""
    return pd.DataFrame({heading: [text]}).to_latex(index=False, escape=True, column_format=TEXT_WIDTH)


def data_table(rows):
    df = pd.DataFrame(rows)
    has_list = [df[c].map(lambda v: isinstance(v, list)).any() for c in df.columns]
    fmt = "".join(LIST_WIDTH if lst else "r" if pd.api.types.is_numeric_dtype(df[c]) else "l"
                  for c, lst in zip(df.columns, has_list))
    for col in df.columns:
        if col != "Key":  # the Key column already sits beside its readable Param name
            df[col] = df[col].map(label)
    df = df.map(lambda v: (", ".join("-" if x is None else str(label(x)) for x in v) or "-") if isinstance(v, list) else v)
    df.columns = [str(c).replace("_", " ") for c in df.columns]
    return df.to_latex(index=False, escape=True, longtable=True, na_rep="-", column_format=fmt,
                       float_format=lambda x: f"{x:.6g}")


def render_report_body(json_path):
    """One report page: its title, then each table's heading, notes and rows."""
    data = json.loads(json_path.read_text(encoding="utf-8"))
    parts = [text_table(data.get("report_title", json_path.stem), "")]
    for name, table in data.get("tables", {}).items():
        parts.append(text_table(name.replace("_", " ").title(), table.get("_notes", "")))
        rows = table.get("rows", [])
        parts.append(data_table(rows) if rows else text_table("", "No rows."))
    return "\n".join(parts)


def jsons_to_single_pdf(json_paths, out_pdf):
    generated = datetime.now().strftime("%d %B %Y, %H:%M")
    tex = PREAMBLE.replace("{generated}", generated) + "\n\\clearpage\n".join(render_report_body(p) for p in json_paths) + "\\end{document}\n"
    # Found on PATH like `where` (Windows) or `which` (Linux, macOS)
    pdflatex = shutil.which("pdflatex")
    if pdflatex is None:
        raise RuntimeError("pdflatex not found on PATH. Install a LaTeX distribution (MiKTeX, TeX Live or MacTeX).")
    out_dir = out_pdf.parent
    tex_path = out_dir / f"{out_pdf.stem}.tex"
    tex_path.write_text(tex, encoding="utf-8")

    for _ in range(2):  # longtable needs two passes for column widths
        res = subprocess.run([pdflatex, "-interaction=nonstopmode", "-halt-on-error", tex_path.name],
                             cwd=str(out_dir), capture_output=True, text=True)
        if res.returncode != 0:
            print(res.stdout[-2000:])
            raise RuntimeError(f"pdflatex failed for {out_pdf.name}")

    for ext in (".aux", ".log", ".tex"):
        (out_dir / f"{out_pdf.stem}{ext}").unlink(missing_ok=True)
    return out_pdf


if __name__ == "__main__":
    if sys.argv[1:]:
        inputs = [Path(p).resolve() for p in sys.argv[1:]]
        out_dir = inputs[0].parent  # the PDF goes next to the first input
    else:
        out_dir = Path(__file__).resolve().parent.parent / "report"
        if not out_dir.is_dir():
            sys.exit(f"Report folder not found: {out_dir}. Run an example first, or pass the JSON files.")
        order = [out_dir / f"{name}.json" for name in (
            "voc_calc_report", "vot_calc_report", "accident_calc_report",
            "carbon_calc_report", "schedule_report", "stage_cost_report")]
        extra = sorted(p for p in out_dir.glob("*.json") if p not in order)
        inputs = [p for p in order + extra if p.exists()]
    if not inputs:
        sys.exit(f"No report JSON files found in {out_dir}.")
    print(f"Generated: {jsons_to_single_pdf(inputs, out_dir / 'lcca_report.pdf')}")
