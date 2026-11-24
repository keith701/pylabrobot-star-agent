"""Snapshots of the deck, the simulation report, and the operator's pre-run checklist."""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Dict, List, Tuple

from pylabrobot.resources import Carrier, Container, Deck, ItemizedResource, Plate, Resource, TipRack

from star_agent import config

if TYPE_CHECKING:
  from star_agent.runtime import RunResult

_SKIP = {"trash", "trash_core96", "waste_block"}


def _labware_parent(c: Resource) -> Resource:
  """The plate / tube rack a container belongs to, or the container itself (e.g. a trough)."""
  for a in _ancestors(c):
    if isinstance(a, ItemizedResource):
      return a
    if isinstance(a, (Carrier, Deck)):
      break
  return c


@dataclass
class Snapshot:
  volumes: Dict[str, Dict[str, float]] = field(default_factory=dict)  # labware -> well -> uL
  tips: Dict[str, int] = field(default_factory=dict)  # tip rack -> tips present

  @staticmethod
  def take(deck: Deck) -> "Snapshot":
    snap = Snapshot()
    for r in deck.get_all_children():
      if r.name in _SKIP or any(a.name in _SKIP for a in _ancestors(r)):
        continue
      if isinstance(r, TipRack):
        snap.tips[r.name] = sum(1 for spot in r.get_all_items() if spot.has_tip())
      elif isinstance(r, Container) and not isinstance(r, Plate):
        owner = _labware_parent(r)
        label = _well_label(r)
        try:
          vol = r.tracker.get_used_volume()
        except Exception:
          continue
        snap.volumes.setdefault(owner.name, {})[label] = round(vol, 2)
    return snap


def _ancestors(r: Resource):
  p = r.parent
  while p is not None:
    yield p
    p = p.parent


def _well_label(r: Resource) -> str:
  for a in _ancestors(r):
    if isinstance(a, ItemizedResource):
      try:
        idx = a.get_all_items().index(r)
      except ValueError:
        return r.name
      rows = a.num_items_y
      return f"{chr(ord('A') + idx % rows)}{idx // rows + 1}"
  return r.name


def _carrier_rows(deck: Deck) -> List[Tuple[str, str, str, str]]:
  """(track, carrier, position, labware) for everything on the deck."""
  rows = []
  for carrier in deck.children:
    if carrier.name in _SKIP:
      continue
    track = _track_of(deck, carrier)
    if isinstance(carrier, Carrier):
      for i, site in sorted(carrier.sites.items()):
        child = site.resource
        if child is None:
          what = "(empty)"
        elif isinstance(child, TipRack):
          what = f"{child.name}: {_tip_description(child)}"
          if not any(s.has_tip() for s in child.get_all_items()):
            what = "(empty, or any tip rack: not used)"
        else:
          what = f"{child.name} ({child.model})"
        rows.append((track, f"{carrier.name} ({carrier.model})", str(i + 1), what))
    else:
      rows.append((track, carrier.name, "-", carrier.model or ""))
  return rows


def _tip_description(rack: TipRack) -> str:
  from star_agent.liquids import _normalise_tip_volume

  tip = rack.get_item(0).make_tip()
  return f"{_normalise_tip_volume(tip.maximal_volume)} uL {'filter' if tip.has_filter else 'non-filter'} tips"


def _track_of(deck: Deck, r: Resource) -> str:
  try:
    x0 = deck.track_to_location(1).x  # type: ignore[attr-defined]
    return str(round((r.location.x - x0) / 22.5) + 1)
  except Exception:
    return "?"


def _changed_wells(before: Dict[str, float], after: Dict[str, float]):
  for well, v0 in before.items():
    v1 = after.get(well, v0)
    if abs(v1 - v0) > 1e-6:
      yield well, v0, v1


def _fmt_wells(wells: List[str], limit: int = 24, num_rows: int = 8) -> str:
  """Compact well list: whole columns as ranges ("columns 2-12"), anything else listed."""
  import re

  by_col: Dict[int, List[str]] = {}
  other: List[str] = []
  for w in wells:
    m = re.fullmatch(r"([A-P])(\d+)", w)
    if m:
      by_col.setdefault(int(m.group(2)), []).append(m.group(1))
    else:
      other.append(w)
  parts: List[str] = []
  full = sorted(c for c, rows in by_col.items() if sorted(rows) == [chr(65 + i) for i in range(num_rows)])
  run: List[int] = []
  for c in full + [None]:  # type: ignore[list-item]
    if run and (c is None or c != run[-1] + 1):
      parts.append(f"column {run[0]}" if len(run) == 1 else f"columns {run[0]}-{run[-1]}")
      run = []
    if c is not None:
      run.append(c)
  for c, rows in sorted(by_col.items()):
    if c not in full:
      parts += [f"{r}{c}" for r in rows]
  parts += other
  if len(parts) > limit:
    return ", ".join(parts[:limit]) + f", ... ({len(wells)} wells)"
  return ", ".join(parts)


def _num_rows(deck: Deck, labware: str) -> int:
  try:
    return deck.get_resource(labware).num_items_y  # type: ignore[attr-defined]
  except Exception:
    return 8


def write_report(path: Path, r: "RunResult", params: dict, deck: Deck) -> Path:
  lines = [
    f"# Simulation report: {r.name}",
    "",
    f"- Result: **{'PASSED' if r.ok else 'FAILED'}** ({'hardware' if r.hardware else 'simulation'})",
    f"- Date: {dt.datetime.now():%Y-%m-%d %H:%M}",
    f"- PyLabRobot {config.PYLABROBOT_VERSION} (commit {config.PYLABROBOT_COMMIT[:9]})",
    "",
  ]
  if r.error:
    lines += ["## Error", "", "```", r.error, "```", "",
              "<details><summary>Traceback</summary>", "", "```", r.error_detail or "", "```",
              "", "</details>", ""]
  lines += ["## Parameters", "", "```", *[f"{k} = {v!r}" for k, v in params.items()], "```", ""]
  if r.warnings:
    lines += ["## Warnings", "", *[f"- {w}" for w in r.warnings], ""]
  if r.before and r.after:
    lines += ["## Tips used", ""]
    for rack, n0 in r.before.tips.items():
      used = n0 - r.after.tips.get(rack, n0)
      if used:
        lines.append(f"- {rack}: {used} tips")
    lines += ["", "## Volume changes (uL)", ""]
    for labware, wells in r.after.volumes.items():
      changes = list(_changed_wells(r.before.volumes.get(labware, {}), wells))
      if not changes:
        continue
      groups: Dict[Tuple[float, float], List[str]] = {}
      for w, a, b in changes:
        groups.setdefault((a, b), []).append(w)
      lines += [f"### {labware}", "", "| wells | before | after | change |", "|---|---|---|---|"]
      rows_ = _num_rows(deck, labware)
      lines += [f"| {_fmt_wells(ws, num_rows=rows_)} | {a:g} | {b:g} | {b - a:+g} |"
                for (a, b), ws in groups.items()]
      lines.append("")
  path.write_text("\n".join(lines), encoding="utf-8")
  return path


def write_checklist(path: Path, r: "RunResult", params: dict, deck: Deck) -> Path:
  from star_agent import deck as deck_module
  from star_agent.labware import unverified_labware_in

  liquids = params.get("liquids", {})
  lines = [f"# Pre-run checklist: {r.name}", ""]
  if not r.ok:
    lines += ["> **Simulation FAILED. Do not run this protocol on the STAR.**", ""]
  if deck_module.IS_PLACEHOLDER:
    lines += ["> **Warning:** the deck layout is still the PLACEHOLDER. Check every position below "
              "against the instrument before running.", ""]
  unverified = unverified_labware_in(deck)
  if unverified:
    lines += [f"> **Warning:** custom labware not yet verified on the STAR: {', '.join(unverified)}",
              ""]

  lines += ["## 1. Deck layout", "", "Load each carrier on the track shown. Labware with A1 at the "
            "back left. Positions are counted from the FRONT of the carrier (1 = front-most).", "",
            "| track | carrier | position | labware |", "|---|---|---|---|"]
  lines += [f"| {t} | {c} | {p} | {l} |" for t, c, p, l in _carrier_rows(deck)]

  lines += ["", "## 2. Liquids to load", ""]
  if r.before:
    any_liquid = False
    for labware, wells in r.before.volumes.items():
      filled = {w: v for w, v in wells.items() if v > 0}
      if not filled:
        continue
      any_liquid = True
      taken = {w: r.usage.get(f"{labware}|{w}", 0.0) for w in filled}
      used = sum(taken.values())
      what = liquids.get(labware, "liquid (type not stated)")
      distinct = sorted(set(filled.values()))
      if len(distinct) == 1:
        where = ("the reservoir" if len(wells) == 1
                 else _fmt_wells(list(filled), num_rows=_num_rows(deck, labware)))
        lines.append(f"- [ ] **{labware}**: {what}, {distinct[0]:g} uL in {where}")
      else:
        lines.append(f"- [ ] **{labware}**: {what}")
        lines += [f"    - {w}: {v:g} uL" for w, v in filled.items()]
      if used > 0:
        most = max(taken.values())
        per_well = "" if len(filled) == 1 else f" (at most {most:g} uL from any one well)"
        source = "these wells" if len(filled) > 1 else "it"
        lines.append(f"    - The protocol aspirates {used:g} uL in total from {source}{per_well}. "
                     "Add your usual dead volume on top of the amounts above.")
      else:
        lines.append("    - Nothing is aspirated from the liquid you load here.")
    if not any_liquid:
      lines.append("- (no starting liquids)")

  lines += ["", "## 3. Tips", ""]
  if r.before:
    for rack, n0 in r.before.tips.items():
      if n0 == 0:
        continue
      used = n0 - (r.after.tips.get(rack, n0) if r.after else n0)
      kind = _tip_description(deck.get_resource(rack))
      state = "full rack (96)" if n0 == 96 else f"{n0} tips (see the protocol's deck setup)"
      flag = f", {used} used" if used else ", not used by this protocol"
      lines.append(f"- [ ] {rack}: {kind}, {state}{flag}")

  lines += ["", "## 4. Empty labware", ""]
  if r.before:
    empties = [lw for lw, wells in r.before.volumes.items()
               if not any(v > 0 for v in wells.values())]
    lines += [f"- [ ] {lw}: clean and empty" for lw in empties] or ["- (none)"]

  lines += [
    "", "## 5. Before pressing start", "",
    "- [ ] VENUS is closed (PyLabRobot and VENUS cannot use the STAR at the same time)",
    "- [ ] STAR is switched on and connected to this PC by USB",
    "- [ ] Tip waste is empty and the waste chute is in place",
    "- [ ] Front cover closed, nothing loose on the deck",
    f"- [ ] Run: `python {r.source_file or r.name + '.py'} --hardware` (it simulates again "
    "first, then asks you to type RUN)",
    "",
  ]
  path.write_text("\n".join(lines), encoding="utf-8")
  return path
