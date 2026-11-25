"""Run a protocol in simulation (default) or on the real STAR, and write the report and checklist.

A protocol module defines three things (see protocols/templates/):

    PARAMS: dict                      # every number the user might change, plus "liquids"
    def build_deck(params) -> Deck    # the layout, including starting volumes
    async def protocol(lh, params)    # the liquid handling steps

and ends with:

    if __name__ == "__main__":
      from star_agent.runtime import run_cli
      run_cli(build_deck, protocol, PARAMS, __file__)

Simulation uses PyLabRobot's STAR chatterbox backend: the real STAR command builder (so firmware
parameter ranges are checked) with nothing sent to an instrument, plus tip and volume tracking
(so running out of liquid, overfilling a well, or reusing a tip raises an error).
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import datetime as dt
import functools
import logging
import sys
import traceback
import warnings
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, List, Optional

from pylabrobot.legacy.liquid_handling import LiquidHandler, Strictness, set_strictness
from pylabrobot.resources import Deck, set_tip_tracking, set_volume_tracking

from star_agent import config
from star_agent.report import Snapshot, write_checklist, write_report

REPO_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = REPO_ROOT / "outputs"

BuildDeck = Callable[[dict], Deck]
Protocol = Callable[[LiquidHandler, dict], Awaitable[None]]

# Methods slowed down when visualising, so each step can be watched.
_STEP_METHODS = (
  "pick_up_tips", "drop_tips", "return_tips", "discard_tips", "aspirate", "dispense",
  "pick_up_tips96", "drop_tips96", "return_tips96", "discard_tips96", "aspirate96", "dispense96",
)


@dataclass
class RunResult:
  name: str
  ok: bool
  hardware: bool
  source_file: Optional[str] = None
  error: Optional[str] = None
  error_detail: Optional[str] = None
  warnings: List[str] = field(default_factory=list)
  report_path: Optional[Path] = None
  checklist_path: Optional[Path] = None
  deck_map_path: Optional[Path] = None
  usage: Dict[str, float] = field(default_factory=dict)  # "labware|well" -> total uL aspirated
  before: Optional[Snapshot] = None
  after: Optional[Snapshot] = None


def simulation_backend():
  """The STAR chatterbox backend configured as this lab's STAR (8 channels, 96 head, no iSWAP)."""
  from pylabrobot.legacy.liquid_handling.backends.hamilton.STAR_backend import (
    DriveConfiguration,
    ExtendedConfiguration,
    MachineConfiguration,
  )
  from pylabrobot.legacy.liquid_handling.backends.hamilton.STAR_chatterbox import (
    STARChatterboxBackend,
  )

  return STARChatterboxBackend(
    num_channels=config.NUM_CHANNELS,
    machine_configuration=MachineConfiguration(
      pip_type_1000ul=True,
      kb_iswap_installed=config.HAS_ISWAP,
      auto_load_installed=True,
      num_pip_channels=config.NUM_CHANNELS,
    ),
    extended_configuration=ExtendedConfiguration(
      left_x_drive_large=True,
      ka_core_96_head_installed=config.HAS_96_HEAD,
      instrument_size_slots=54,
      auto_load_size_slots=54,
      tip_waste_x_position=800.0,
      left_x_drive=DriveConfiguration(
        iswap_installed=config.HAS_ISWAP, core_96_head_installed=config.HAS_96_HEAD
      ),
    ),
  )


def hardware_backend():
  """The real STAR over USB. Only ever created after the operator has typed confirmation."""
  from pylabrobot.legacy.liquid_handling.backends.hamilton.STAR_backend import STARBackend

  return STARBackend()


async def _wait_for_browser(vis, timeout: float = 60.0) -> None:
  """Start the run only once the browser page has connected (it can take a while to open), so
  the first steps aren't missed."""
  url = f"http://127.0.0.1:{vis.fs_port}"
  print(f"Visualiser: waiting for the browser to connect ({url}) ...", flush=True)
  waited = 0.0
  while not vis.has_connection() and waited < timeout:
    await asyncio.sleep(0.5)
    waited += 0.5
  if vis.has_connection():
    print("Visualiser: connected. If the deck area looks empty, click the Home button "
          "(left toolbar) to re-centre the view.", flush=True)
    await asyncio.sleep(1)  # let the page draw the deck before the first step
  else:
    print(f"Visualiser: no browser connected after {timeout:.0f} s - running anyway. "
          f"Open {url} to watch.", flush=True)


async def _hold_visualizer(vis) -> None:
  """Keep the visualiser running after the last step so the final deck can be inspected.
  Closing the visualiser stops its server, and the page would stop updating."""
  if not sys.stdin or not sys.stdin.isatty():
    return
  loop = asyncio.get_running_loop()
  with contextlib.suppress(EOFError, KeyboardInterrupt):
    await loop.run_in_executor(
      None, input,
      "Visualiser: run finished. Press Enter to close the visualiser and write the report... ")


def _slow_down(lh: LiquidHandler, delay: float) -> None:
  for name in _STEP_METHODS:
    original = getattr(lh, name, None)
    if original is None:
      continue

    @functools.wraps(original)
    async def wrapped(*args, __original=original, **kwargs):
      result = await __original(*args, **kwargs)
      await asyncio.sleep(delay)
      return result

    setattr(lh, name, wrapped)


def _track_usage(lh: LiquidHandler, usage: Dict[str, float]) -> None:
  """Count every uL aspirated, per labware, so the checklist can say how much each one needs."""
  from pylabrobot.resources import Container, Plate

  from star_agent.report import _labware_parent, _well_label

  def add(container, volume):
    key = f"{_labware_parent(container).name}|{_well_label(container)}"
    usage[key] = usage.get(key, 0.0) + float(volume)

  aspirate, aspirate96 = lh.aspirate, lh.aspirate96

  @functools.wraps(aspirate)
  async def tracked_aspirate(resources, vols, *args, **kwargs):
    await aspirate(resources, vols, *args, **kwargs)
    for r, v in zip(resources, vols):
      add(r, v)

  @functools.wraps(aspirate96)
  async def tracked_aspirate96(resource, volume, *args, **kwargs):
    await aspirate96(resource, volume, *args, **kwargs)
    if isinstance(resource, Plate):
      wells = resource.get_all_items()
      if len(wells) == 1:
        add(wells[0], volume * 96)
      else:
        for w in wells:
          add(w, volume)
    elif isinstance(resource, Container):
      add(resource, volume * 96)
    else:
      for w in resource:
        add(w, volume)

  lh.aspirate = tracked_aspirate  # type: ignore[method-assign]
  lh.aspirate96 = tracked_aspirate96  # type: ignore[method-assign]


class _WarningCollector(logging.Handler):
  def __init__(self):
    super().__init__(level=logging.WARNING)
    self.messages: List[str] = []

  def emit(self, record):
    self.messages.append(f"[{record.name}] {record.getMessage()}")


async def run_protocol_async(
  build_deck: BuildDeck,
  protocol: Protocol,
  params: dict,
  name: str,
  hardware: bool = False,
  visualize: bool = False,
  step_delay: float = 0.4,
  write_outputs: bool = True,
  source_file: Optional[str] = None,
) -> RunResult:
  """Build the deck, run the protocol, and (by default) write report.md and checklist.md."""
  set_tip_tracking(True)
  set_volume_tracking(True)
  set_strictness(Strictness.STRICT)  # unknown keyword arguments are errors, not silent no-ops

  result = RunResult(name=name, ok=False, hardware=hardware, source_file=source_file)
  collector = _WarningCollector()
  plr_logger = logging.getLogger("pylabrobot")
  plr_logger.addHandler(collector)

  deck = build_deck(params)
  result.before = Snapshot.take(deck)
  backend = hardware_backend() if hardware else simulation_backend()
  lh = LiquidHandler(backend=backend, deck=deck)
  vis = None

  with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    try:
      await lh.setup()
      _track_usage(lh, result.usage)
      if visualize:
        from pylabrobot.visualizer.visualizer import Visualizer

        vis = Visualizer(resource=lh)
        await vis.setup()
        _slow_down(lh, step_delay)
        await _wait_for_browser(vis)
      await protocol(lh, params)
      result.ok = True
      if vis is not None:
        await _hold_visualizer(vis)
    except Exception as e:  # report every failure in plain terms
      result.error = f"{type(e).__name__}: {e}"
      result.error_detail = traceback.format_exc()
    finally:
      result.after = Snapshot.take(deck)
      with contextlib.suppress(Exception):
        await lh.stop()
      if vis is not None:
        with contextlib.suppress(Exception):
          await vis.stop()
      plr_logger.removeHandler(collector)

  result.warnings = collector.messages + [
    f"[{w.category.__name__}] {w.message}"
    for w in caught
    if not issubclass(w.category, DeprecationWarning) or "star_agent" in str(w.filename)
    or "protocols" in str(w.filename)
  ]

  if write_outputs:
    out = OUTPUT_DIR / name
    out.mkdir(parents=True, exist_ok=True)
    result.report_path = write_report(out / "report.md", result, params, deck)
    # The checklist and deck map describe the deck as the operator must load it: fresh build.
    from star_agent.deck_map import write_deck_map

    result.deck_map_path = write_deck_map(out / "deck_map.html", result, params,
                                          build_deck(params))
    result.checklist_path = write_checklist(out / "checklist.md", result, params,
                                            build_deck(params))
  return result


def run_protocol(*args, **kwargs) -> RunResult:
  return asyncio.run(run_protocol_async(*args, **kwargs))


def _hardware_gate(deck: Deck, name: str, args) -> bool:
  """Refuse unsafe hardware runs; otherwise ask the operator to type RUN."""
  from star_agent.labware import unverified_labware_in

  problems = []
  unverified = unverified_labware_in(deck)
  if unverified and not args.accept_unverified_labware:
    problems.append(
      f"Custom labware not yet verified on the STAR: {unverified}. Verify it, or pass "
      "--accept-unverified-labware."
    )
  if problems:
    print("\nNOT RUNNING ON HARDWARE:\n - " + "\n - ".join(problems))
    return False
  print(
    "\n*** REAL HARDWARE RUN ***\n"
    f"Protocol: {name}\n"
    "Before continuing: VENUS is closed, carriers and labware are loaded exactly as on the deck\n"
    "map (deck_map.html), all liquids are loaded,\n"
    "tip racks are full, the tip waste is empty, and the front cover is closed.\n"
  )
  return input('Type RUN to start, anything else to cancel: ').strip() == "RUN"


def run_cli(build_deck: BuildDeck, protocol: Protocol, params: dict, file: str) -> None:
  """Command line entry point used at the bottom of every protocol file."""
  name = Path(file).stem
  try:
    source = Path(file).resolve().relative_to(REPO_ROOT).as_posix()
  except ValueError:
    source = Path(file).name
  parser = argparse.ArgumentParser(description=f"Run protocol {name} (simulation by default).")
  parser.add_argument("--hardware", action="store_true",
                      help="run on the real STAR (simulates first; asks for confirmation)")
  parser.add_argument("--visualize", action="store_true",
                      help="open the deck visualiser in a browser and step through the run")
  parser.add_argument("--step-delay", type=float, default=0.4)
  parser.add_argument("--accept-unverified-labware", action="store_true")
  args = parser.parse_args()

  sim = run_protocol(build_deck, protocol, params, name=name, visualize=args.visualize,
                     step_delay=args.step_delay, source_file=source)
  _print_summary(sim)
  if not args.hardware:
    sys.exit(0 if sim.ok else 1)
  if not sim.ok:
    print("\nSimulation failed, so the hardware run is cancelled.")
    sys.exit(1)
  if not _hardware_gate(build_deck(params), name, args):
    print("Cancelled.")
    sys.exit(1)
  hw = run_protocol(build_deck, protocol, params, name=f"{name}_hardware", hardware=True,
                    source_file=source)
  _print_summary(hw)
  sys.exit(0 if hw.ok else 1)


async def run_notebook_async(build_deck: BuildDeck, protocol: Protocol, params: dict, name: str,
                             source_file: Optional[str] = None, hardware: bool = False,
                             visualize: bool = True) -> RunResult:
  """Notebook entry point: simulate (optionally visualised); on hardware, simulate first + gate."""
  sim = await run_protocol_async(build_deck, protocol, params, name=name, visualize=visualize,
                                 source_file=source_file)
  _print_summary(sim)
  if not hardware or not sim.ok:
    if hardware:
      print("\nSimulation failed, so the hardware run is cancelled.")
    return sim
  gate_args = argparse.Namespace(accept_unverified_labware=False)
  if not _hardware_gate(build_deck(params), name, gate_args):
    print("Cancelled.")
    return sim
  hw = await run_protocol_async(build_deck, protocol, params, name=f"{name}_hardware",
                                hardware=True, source_file=source_file)
  _print_summary(hw)
  return hw


def _print_summary(r: RunResult) -> None:
  where = "HARDWARE" if r.hardware else "SIMULATION"
  print(f"\n{where} {'PASSED' if r.ok else 'FAILED'}: {r.name}")
  if r.error:
    print(f"  Error: {r.error}")
  for w in r.warnings[:20]:
    print(f"  Warning: {w}")
  if r.report_path:
    print(f"  Report:    {r.report_path}")
    print(f"  Checklist: {r.checklist_path}")
    print(f"  Deck map:  {r.deck_map_path}  (open in a browser, print for the operator)")


def load_protocol_module(path: str | Path):
  """Import a protocol file and return (module, build_deck, protocol, PARAMS)."""
  import importlib.util

  path = Path(path).resolve()
  spec = importlib.util.spec_from_file_location(f"protocol_{path.stem}", path)
  if spec is None or spec.loader is None:
    raise ImportError(f"cannot import {path}")
  module = importlib.util.module_from_spec(spec)
  spec.loader.exec_module(module)
  for attr in ("PARAMS", "build_deck", "protocol"):
    if not hasattr(module, attr):
      raise AttributeError(f"{path.name} must define {attr} (see protocols/templates/)")
  return module, module.build_deck, module.protocol, module.PARAMS


def params_with_overrides(params: dict, overrides: Dict[str, Any]) -> dict:
  merged = dict(params)
  merged.update(overrides)
  return merged


def now() -> str:
  return dt.datetime.now().strftime("%Y-%m-%d %H:%M")
