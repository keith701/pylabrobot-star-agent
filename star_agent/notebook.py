"""Turn a protocol .py file into a Jupyter notebook next to it.

The .py file is the source of truth; the notebook is generated from it, so never edit the notebook
by hand (regenerate it instead):

    python -m star_agent.notebook protocols/drafts/my_protocol.py

Cells come from the `# %%` markers in the .py file. `# %% [markdown]` cells become text. The
final `if __name__ == "__main__":` cell is replaced by a run cell that simulates by default.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path
from typing import List, Tuple

import nbformat

RUN_CELL = '''# Run. Simulation unless HARDWARE = True (only on the STAR PC, after the checklist is done).
from star_agent.runtime import run_notebook_async

HARDWARE = False   # True = real STAR: simulates first, then asks you to type RUN
VISUALIZE = True   # opens the deck visualiser in your browser and steps through the run

result = await run_notebook_async(build_deck, protocol, PARAMS, name={name!r},
                                  source_file={source!r}, hardware=HARDWARE,
                                  visualize=VISUALIZE)
'''


def _split_cells(source: str) -> List[Tuple[str, str, str]]:
  """[(kind, title, body)] split on '# %%' lines."""
  cells: List[Tuple[str, str, str]] = []
  kind, title, buf = "code", "", []
  for line in source.splitlines():
    if line.startswith("# %%"):
      if buf and "".join(buf).strip():
        cells.append((kind, title, "\n".join(buf).strip("\n")))
      header = line[4:].strip()
      kind = "markdown" if header.startswith("[markdown]") else "code"
      title = header.replace("[markdown]", "").strip()
      buf = []
    else:
      buf.append(line)
  if buf and "".join(buf).strip():
    cells.append((kind, title, "\n".join(buf).strip("\n")))
  return cells


def convert(py_path: str | Path) -> Path:
  py_path = Path(py_path).resolve()
  source = py_path.read_text(encoding="utf-8")
  docstring = ast.get_docstring(ast.parse(source)) or ""
  repo_root = Path(__file__).resolve().parent.parent
  try:
    rel = py_path.relative_to(repo_root).as_posix()
  except ValueError:
    rel = py_path.name

  nb = nbformat.v4.new_notebook()
  nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
  nb.cells.append(nbformat.v4.new_markdown_cell(
    f"*Generated from `{rel}`. Edit the .py file and regenerate; do not edit this notebook.*\n\n"
    + "```\n" + docstring + "\n```"))
  nb.cells.append(nbformat.v4.new_code_cell(
    f"__file__ = {py_path.name!r}  # lets the protocol find files relative to itself"))

  for i, (kind, title, body) in enumerate(_split_cells(source)):
    if i == 0 and kind == "code" and body.lstrip().startswith('"""'):
      # the module docstring, already shown above
      rest = body.split('"""', 2)[-1].strip()
      if not rest:
        continue
      body = rest
    if kind == "markdown":
      text = "\n".join(l[2:] if l.startswith("# ") else l.lstrip("#") for l in body.splitlines())
      nb.cells.append(nbformat.v4.new_markdown_cell(text))
      continue
    if body.lstrip().startswith('if __name__ == "__main__":'):
      nb.cells.append(nbformat.v4.new_markdown_cell("## Run"))
      nb.cells.append(nbformat.v4.new_code_cell(RUN_CELL.format(name=py_path.stem, source=rel)))
      continue
    if title:
      nb.cells.append(nbformat.v4.new_markdown_cell(f"## {title}"))
    nb.cells.append(nbformat.v4.new_code_cell(body))

  out = py_path.with_suffix(".ipynb")
  nbformat.write(nb, out)
  return out


if __name__ == "__main__":
  for arg in sys.argv[1:]:
    print(convert(arg))
