"""Printable deck map: a top-down drawing of the deck, saved as outputs/<protocol>/deck_map.html.

The drawing is as seen standing in front of the STAR: left of the page = left of the deck, top of
the page = BACK of the deck, bottom = FRONT. Each carrier shows its Hamilton part name and the
track its left edge sits on; each position shows what goes there, colour-coded by role, with the
starting liquid and volume. Prints on one A4 landscape sheet.
"""

from __future__ import annotations

import datetime as dt
import html
from pathlib import Path
from typing import TYPE_CHECKING, Dict, List

from pylabrobot.resources import Carrier, Deck, TipRack

from star_agent.deck import CARRIER_LABEL, hamilton_part, layout_of

if TYPE_CHECKING:
  from star_agent.runtime import RunResult

ROLE_STYLE = {  # fill, stroke, label
  "tips": ("#dfe6ee", "#5b6b7c", "Tips"),
  "source": ("#d6e8fa", "#2f6fb0", "Source"),
  "working": ("#fbebc6", "#b07a12", "Working plate"),
  "destination": ("#d9f0d9", "#2e7d32", "Destination"),
  None: ("#eeeeee", "#777777", "Other"),
}
_SKIP = {"trash", "trash_core96", "waste_block"}


def _esc(s: str) -> str:
  return html.escape(str(s), quote=True)


def _contents(r, before, liquids: Dict[str, str]) -> List[str]:
  """Short text lines describing what to load in this labware."""
  from star_agent.liquids import _normalise_tip_volume
  from star_agent.report import _fmt_wells, _num_rows

  if isinstance(r, TipRack):
    tip = r.get_item(0).make_tip()
    n = before.tips.get(r.name, 0) if before else 0
    kind = f"{_normalise_tip_volume(tip.maximal_volume)} uL {'filter' if tip.has_filter else 'non-filter'}"
    return [kind, "full rack" if n == 96 else f"{n} tips"]
  lines = []
  if r.name in liquids:
    lines.append(liquids[r.name])
  vols = (before.volumes.get(r.name, {}) if before else {})
  filled = {w: v for w, v in vols.items() if v > 0}
  if filled:
    distinct = sorted(set(filled.values()))
    if len(vols) == 1:
      lines.append(f"fill {_vol(distinct[0])}")
    elif len(distinct) == 1:
      lines.append(f"{_vol(distinct[0])} in {_fmt_wells(list(filled), limit=4, num_rows=_num_rows_safe(r))}")
    else:
      lines.append(f"{len(filled)} wells, {distinct[0]:g}-{distinct[-1]:g} uL (see checklist)")
  else:
    lines.append("empty")
  return lines


def _vol(v: float) -> str:
  return f"{v / 1000:g} mL" if v >= 1000 else f"{v:g} uL"


def _num_rows_safe(r) -> int:
  return getattr(r, "num_items_y", 8)


def _svg(deck: Deck, before, liquids: Dict[str, str], roles: Dict[str, str]) -> str:
  """Schematic, not to scale left-right: one column per carrier (left to right in track order,
  track number in the header); positions keep their true front-to-back placement."""
  carriers = sorted((c for c in deck.children if c.name not in _SKIP),
                    key=lambda c: c.get_absolute_location().x)
  if not carriers:
    return "<p>(nothing on the deck)</p>"
  x0 = deck.track_to_location(1).x  # type: ignore[attr-defined]
  y_lo = min(c.get_absolute_location().y for c in carriers)
  y_hi = max(c.get_absolute_location().y + c.get_absolute_size_y() for c in carriers)
  pad, gap, header = 10, 14, 44
  widths = [max(170.0, c.get_absolute_size_x() * 1.3) for c in carriers]
  width = pad * 2 + sum(widths) + gap * (len(carriers) - 1)
  height = pad * 2 + header + (y_hi - y_lo) + 22

  def Y(y):  # back of the deck at the top
    return pad + header + (y_hi - y)

  out = [f'<svg viewBox="0 0 {width:.0f} {height:.0f}" xmlns="http://www.w3.org/2000/svg" '
         'font-family="Segoe UI, Arial, sans-serif">']
  cx_draw = pad
  for c, cw in zip(carriers, widths):
    cy, ch = c.get_absolute_location().y, c.get_absolute_size_y()
    track = int(round((c.get_absolute_location().x - x0) / 22.5)) + 1
    n_tracks = int(round(c.get_absolute_size_x() / 22.5))
    out.append(f'<rect x="{cx_draw:.1f}" y="{Y(cy + ch):.1f}" width="{cw:.1f}" height="{ch:.1f}" '
               'fill="#fafafa" stroke="#444" stroke-width="1.2" rx="3"/>')
    span = f"tracks {track}-{track + n_tracks - 1}" if n_tracks > 1 else f"track {track}"
    out.append(f'<text x="{cx_draw:.1f}" y="{pad + 14:.1f}" font-size="14" font-weight="700">'
               f'Track {track}</text>')
    out.append(f'<text x="{cx_draw + 62:.1f}" y="{pad + 14:.1f}" font-size="9" fill="#555">'
               f'({_esc(span)})</text>')
    out.append(f'<text x="{cx_draw:.1f}" y="{pad + 28:.1f}" font-size="10" font-weight="600">'
               f'{_esc(hamilton_part(c.model or ""))}</text>')
    out.append(f'<text x="{cx_draw:.1f}" y="{pad + 40:.1f}" font-size="9" fill="#555">'
               f'{_esc(c.name)}</text>')
    if isinstance(c, Carrier):
      for i, site in sorted(c.sites.items()):
        sy = site.get_absolute_location().y
        r = site.resource
        sh = r.get_absolute_size_y() if r is not None else site.get_absolute_size_y()
        x, w, top = cx_draw + 5, cw - 10, Y(sy + sh)
        if r is None:
          out.append(f'<rect x="{x:.1f}" y="{top:.1f}" width="{w:.1f}" height="{sh:.1f}" '
                     'fill="none" stroke="#bbb" stroke-dasharray="4 3" rx="2"/>')
          out.append(f'<text x="{x + 5:.1f}" y="{top + 14:.1f}" font-size="10" fill="#999">'
                     f'pos {i + 1}: leave empty</text>')
          continue
        fill, stroke, _ = ROLE_STYLE.get(roles.get(r.name), ROLE_STYLE[None])
        out.append(f'<rect x="{x:.1f}" y="{top:.1f}" width="{w:.1f}" height="{sh:.1f}" '
                   f'fill="{fill}" stroke="{stroke}" stroke-width="1.6" rx="2"/>')
        model = "" if isinstance(r, TipRack) else (r.model or "")
        lines = [f"pos {i + 1}: {r.name}"] + ([model] if model else []) +           _contents(r, before, liquids)
        max_chars = int(w / 5.6)
        for k, line in enumerate(lines[: max(1, int((sh - 4) / 13))]):
          text = line if len(line) <= max_chars else line[: max_chars - 1] + "…"
          style = ' font-size="11" font-weight="700"' if k == 0 else ' font-size="9.5"'
          out.append(f'<text x="{x + 5:.1f}" y="{top + 15 + k * 13:.1f}"{style}>'
                     f'{_esc(text)}</text>')
    cx_draw += cw + gap
  out.append(f'<text x="{pad}" y="{height - 8:.1f}" font-size="10" fill="#555">'
             'FRONT of the deck (nearest you). Columns are in track order, left to right; '
             'widths are not to scale.</text>')
  out.append("</svg>")
  return "\n".join(out)


def write_deck_map(path: Path, r: "RunResult", params: dict, deck: Deck) -> Path:
  from star_agent.labware import unverified_labware_in

  placements, roles = layout_of(deck)
  liquids = params.get("liquids", {})
  legend = "".join(
    f'<span class="key"><span class="sw" style="background:{f};border-color:{s}"></span>{l}</span>'
    for k, (f, s, l) in ROLE_STYLE.items() if k is not None)
  warnings = []
  if not r.ok:
    warnings.append("Simulation FAILED - do not run this protocol.")
  unverified = unverified_labware_in(deck)
  if unverified:
    warnings.append("Custom labware not yet verified on the STAR: " + ", ".join(unverified))
  rows = "".join(
    f"<tr><td>{p.track}</td><td>{_esc(p.carrier_name)}<br><small>{_esc(hamilton_part(p.carrier_model))}"
    f"</small></td><td>{p.position}</td><td>{_esc(p.resource_name)}</td>"
    f"<td>{_esc(ROLE_STYLE.get(p.role, ROLE_STYLE[None])[2])}</td>"
    f"<td>{_esc('; '.join(_contents(deck.get_resource(p.resource_name), r.before, liquids)))}</td></tr>"
    for p in sorted(placements, key=lambda p: (p.track, p.position)))
  page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>Deck map - {_esc(r.name)}</title>
<style>
  @page {{ size: A4 landscape; margin: 10mm; }}
  body {{ font-family: "Segoe UI", Arial, sans-serif; margin: 16px; color: #222; background: #fff; }}
  h1 {{ font-size: 18px; margin: 0 0 4px; }}
  .meta {{ font-size: 12px; color: #555; margin-bottom: 8px; }}
  .warn {{ background: #fdecea; border: 1px solid #c62828; padding: 6px 10px; margin: 6px 0;
          font-size: 13px; }}
  .legend {{ font-size: 12px; margin: 6px 0 10px; }}
  .key {{ margin-right: 14px; white-space: nowrap; }}
  .sw {{ display: inline-block; width: 12px; height: 12px; border: 1.5px solid; margin-right: 4px;
        vertical-align: -2px; }}
  svg {{ width: 100%; height: auto; max-height: 150mm; border: 1px solid #ccc; }}
  table {{ border-collapse: collapse; font-size: 11px; margin-top: 10px; width: 100%; }}
  th, td {{ border: 1px solid #ccc; padding: 3px 6px; text-align: left; vertical-align: top; }}
  th {{ background: #f3f3f3; }}
  .table-page {{ page-break-before: always; }}
</style></head><body>
<h1>Deck map: {_esc(r.name)}</h1>
<div class="meta">Generated {dt.datetime.now():%Y-%m-%d %H:%M} from {_esc(r.source_file or r.name)}.
Simulation {'PASSED' if r.ok else 'FAILED'}. View from the front of the STAR: back of the deck at the
top. Position 1 is the FRONT-most position on each carrier. Load A1 at the back left.</div>
{''.join(f'<div class="warn">{_esc(w)}</div>' for w in warnings)}
<div class="legend">{legend}</div>
{_svg(deck, r.before, liquids, roles)}
<div class="table-page">
<table><tr><th>Track</th><th>Carrier</th><th>Position<br>(1 = front)</th><th>Labware</th>
<th>Role</th><th>Load</th></tr>{rows}</table>
</div>
</body></html>"""
  path.write_text(page, encoding="utf-8")
  return path
