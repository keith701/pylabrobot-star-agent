import argparse
from pathlib import Path

import nbformat

from star_agent import deck as deck_module
from star_agent.notebook import convert
from star_agent.runtime import _hardware_gate

ROOT = Path(__file__).resolve().parent.parent


def test_notebook_has_run_cell_and_no_main_guard(tmp_path):
  src = ROOT / "protocols/templates/serial_dilution.py"
  copy = tmp_path / "p.py"
  copy.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
  nb = nbformat.read(convert(copy), as_version=4)
  code = "\n".join(c.source for c in nb.cells if c.cell_type == "code")
  assert "run_notebook_async" in code and "HARDWARE = False" in code
  assert '__name__ == "__main__"' not in code


def test_hardware_refused_on_placeholder_deck(monkeypatch):
  monkeypatch.setattr(deck_module, "IS_PLACEHOLDER", True)
  monkeypatch.setattr("builtins.input", lambda *_: (_ for _ in ()).throw(AssertionError("asked")))
  args = argparse.Namespace(i_have_checked_the_deck=False, accept_unverified_labware=False)
  assert _hardware_gate(deck_module.standard_deck(), "x", args) is False


def test_hardware_needs_typed_run(monkeypatch):
  monkeypatch.setattr(deck_module, "IS_PLACEHOLDER", False)
  monkeypatch.setattr("builtins.input", lambda *_: "yes")
  args = argparse.Namespace(i_have_checked_the_deck=False, accept_unverified_labware=False)
  assert _hardware_gate(deck_module.standard_deck(), "x", args) is False
