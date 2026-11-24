"""Every template must simulate cleanly with its default parameters, and produce sane volumes."""

from pathlib import Path

import pytest

from star_agent.runtime import load_protocol_module, params_with_overrides, run_protocol

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = sorted((ROOT / "protocols" / "templates").glob("*.py"))
LIBRARY = sorted((ROOT / "protocols" / "library").glob("*/protocol.py"))


def _run(path, **overrides):
  _, build_deck, protocol, params = load_protocol_module(path)
  return run_protocol(build_deck, protocol, params_with_overrides(params, overrides),
                      name=f"test_{Path(path).stem}", write_outputs=False)


@pytest.mark.parametrize("path", TEMPLATES + LIBRARY, ids=lambda p: p.parent.name + "/" + p.stem)
def test_simulates_cleanly(path):
  r = _run(path)
  assert r.ok, r.error_detail


def test_serial_dilution_volumes():
  r = _run(ROOT / "protocols/templates/serial_dilution.py")
  vols = r.after.volumes["dilution_plate"]
  assert all(vols[f"{row}{c}"] == pytest.approx(100) for row in "ABCDEFGH" for c in range(1, 13))


def test_replication_copies():
  r = _run(ROOT / "protocols/templates/plate_replication.py", num_copies=2, volume=10.0)
  assert r.after.volumes["copy_plate_2"]["H12"] == pytest.approx(10)
  assert r.after.volumes["source_plate"]["A1"] == pytest.approx(80)


def test_reformat_fills_every_384_well():
  r = _run(ROOT / "protocols/templates/reformat_96_to_384.py")
  vols = r.after.volumes["destination_384"]
  assert len(vols) == 384 and all(v == pytest.approx(5) for v in vols.values())


def test_reagent_addition_8_channel_mode():
  r = _run(ROOT / "protocols/templates/reagent_addition.py", use_96_head=False, columns=[1, 2])
  vols = r.after.volumes["assay_plate_1"]
  assert vols["A2"] == pytest.approx(75) and vols["A3"] == pytest.approx(50)


def test_normalisation_hits_target_and_skips_low_samples():
  path = ROOT / "protocols/templates/normalisation.py"
  module, *_ = load_protocol_module(path)
  transfers, skipped = module.plan(module.PARAMS)
  r = _run(path)
  dest = r.after.volumes["normalised_plate"]
  for well, sample, diluent in transfers:
    assert dest[well] == pytest.approx(module.PARAMS["final_volume"])
  assert [w for w, _ in skipped] == ["F1"] and dest["F1"] == 0


def test_volume_errors_are_caught():
  # 300 uL per well into a 360 uL plate already holding 100 uL must fail in simulation.
  r = _run(ROOT / "protocols/templates/reagent_addition.py", volume=300.0,
           existing_volume_per_well=100.0, tip_volume=1000)
  assert not r.ok
