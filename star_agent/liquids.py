"""Choose Hamilton liquid classes for a liquid, so protocols don't silently pipette everything as water.

The STAR backend falls back to the *water* liquid class unless it is given one. These helpers look
up the right class for the liquid, the tip on each channel, and the dispense mode, and return the
keyword arguments to pass straight to `lh.aspirate` / `lh.dispense` (8 channels) or
`lh.aspirate96` / `lh.dispense96` (96 head).

Use the same liquid and mode for an aspirate and the dispense that follows it: the class corrects
the aspirated volume and sets air gaps for that dispense mode.

    kw = liquid_kwargs(lh, "DMSO", use_channels=[0, 1, 2, 3], mode="jet_empty")
    await lh.aspirate(wells, vols=[20] * 4, use_channels=[0, 1, 2, 3], **kw)
    await lh.dispense(dest, vols=[20] * 4, use_channels=[0, 1, 2, 3], **kw)
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple

from pylabrobot.hamilton.star.liquid_classes.mapping import get_star_liquid_class, star_mapping
from pylabrobot.resources.liquid import Liquid

# Dispense modes, named as in VENUS liquid class names.
#   jet_empty     : DispenseJet_Empty      - free dispense from above, tip emptied (blow-out)
#   jet_part      : DispenseJet_Part       - free dispense, partial (multi-dispense / aliquoting)
#   surface_empty : DispenseSurface_Empty  - dispense at/into the liquid surface, tip emptied
#   surface_part  : DispenseSurface_Part   - surface dispense, partial
MODES: Dict[str, Tuple[bool, bool]] = {
  "jet_empty": (True, True),
  "jet_part": (True, False),
  "surface_empty": (False, True),
  "surface_part": (False, False),
}

# Friendly names users are likely to type -> PLR Liquid. Aqueous buffers and media have no class of
# their own on the STAR and are conventionally pipetted with the water classes.
ALIASES: Dict[str, Liquid] = {
  "water": Liquid.WATER,
  "buffer": Liquid.WATER,
  "aqueous": Liquid.WATER,
  "media": Liquid.WATER,
  "medium": Liquid.WATER,
  "pbs": Liquid.WATER,
  "dmso": Liquid.DMSO,
  "ethanol": Liquid.ETHANOL,
  "etoh": Liquid.ETHANOL,
  "serum": Liquid.SERUM,
  "plasma": Liquid.PLASMA,
  "glycerol": Liquid.GLYCERIN,
  "glycerin": Liquid.GLYCERIN,
  "glycerol 80%": Liquid.GLYCERIN80,
  "glycerin 80%": Liquid.GLYCERIN80,
  "methanol": Liquid.METHANOL,
  "acetonitrile": Liquid.ACETONITRILE,
  "octanol": Liquid.OCTANOL,
  "blood": Liquid.BLOOD,
  "chloroform": Liquid.CHLOROFORM,
}


class NoLiquidClassError(ValueError):
  """No Hamilton liquid class exists for this liquid / tip / mode combination."""


def to_liquid(liquid: str | Liquid) -> Liquid:
  if isinstance(liquid, Liquid):
    return liquid
  key = liquid.strip().lower()
  if key in ALIASES:
    return ALIASES[key]
  for member in Liquid:
    if key in (member.name.lower(), member.value.lower()):
      return member
  raise ValueError(
    f"Unknown liquid {liquid!r}. Known names: {sorted(ALIASES)} "
    f"or any of {[m.name for m in Liquid]}"
  )


def _normalise_tip_volume(v: float) -> int:
  return int({15.0: 10.0, 60.0: 50.0, 65.0: 50.0, 345.0: 300.0, 360.0: 300.0, 400.0: 300.0,
              1065.0: 1000.0, 1250.0: 1000.0}.get(v, v))


def available_modes(liquid: str | Liquid, tip_volume: float, has_filter: bool,
                    head96: bool = False) -> List[str]:
  """Which dispense modes have a liquid class for this liquid and tip."""
  liq = to_liquid(liquid)
  tv = _normalise_tip_volume(tip_volume)
  return [m for m, (jet, bo) in MODES.items()
          if (tv, head96, True, has_filter, liq, jet, bo) in star_mapping]


def find_class(liquid: str | Liquid, tip_volume: float, has_filter: bool, mode: str,
               head96: bool = False):
  """Return the HamiltonLiquidClass, or raise NoLiquidClassError listing what does exist."""
  if mode not in MODES:
    raise ValueError(f"mode must be one of {list(MODES)}, not {mode!r}")
  liq = to_liquid(liquid)
  jet, blow_out = MODES[mode]
  hlc = get_star_liquid_class(tip_volume=tip_volume, is_core=head96, is_tip=True,
                              has_filter=has_filter, liquid=liq, jet=jet, blow_out=blow_out)
  if hlc is None:
    alt_modes = available_modes(liq, tip_volume, has_filter, head96)
    alt_tips = [
      f"{tv} uL{' filter' if f else ''}"
      for tv in (50, 300, 1000) for f in (False, True)
      if (tv, head96, True, f, liq, jet, blow_out) in star_mapping
    ]
    where = "96 head" if head96 else "8 channels"
    raise NoLiquidClassError(
      f"No Hamilton liquid class for {liq.value} with {_normalise_tip_volume(tip_volume)} uL "
      f"{'filter' if has_filter else 'non-filter'} tips, mode {mode}, on the {where}. "
      f"Modes that exist for this tip: {alt_modes or 'none'}. "
      f"Tips that support {mode}: {alt_tips or 'none'}. "
      "Ask the user which to change (tip, mode, or treat the liquid as another class)."
    )
  return hlc


def liquid_kwargs(lh, liquid: str | Liquid, use_channels: Optional[Sequence[int]] = None,
                  mode: str = "jet_empty", n: Optional[int] = None) -> dict:
  """Backend kwargs for `lh.aspirate` / `lh.dispense` on the independent channels.

  Tips must already be picked up. Give `use_channels` (recommended) or `n` (= first n channels).
  """
  if use_channels is None:
    if n is None:
      raise ValueError("give use_channels or n")
    use_channels = list(range(n))
  jet, blow_out = MODES[mode]
  classes = []
  for ch in use_channels:
    tip = lh.head[ch].get_tip()  # raises NoTipError if the channel has no tip
    classes.append(find_class(liquid, tip.maximal_volume, tip.has_filter, mode))
  k = len(use_channels)
  return {"hamilton_liquid_classes": classes, "jet": [jet] * k, "blow_out": [blow_out] * k}


def liquid_kwargs96(lh, liquid: str | Liquid, mode: str = "jet_empty") -> dict:
  """Backend kwargs for `lh.aspirate96` / `lh.dispense96`. Tips must already be on the 96 head."""
  tip = next(ch.get_tip() for ch in lh.head96.values() if ch.has_tip)
  jet, blow_out = MODES[mode]
  return {"hlc": find_class(liquid, tip.maximal_volume, tip.has_filter, mode, head96=True),
          "jet": jet, "blow_out": blow_out}


def describe_options() -> str:
  """Human-readable table of which liquid / tip / mode combinations exist (for the agent)."""
  rows = {}
  for (tv, core, is_tip, filt, liq, jet, bo) in star_mapping:
    if not is_tip or tv not in (50, 300, 1000):
      continue
    mode = next(m for m, v in MODES.items() if v == (jet, bo))
    rows.setdefault((liq.value, "96 head" if core else "8 channels"), set()).add(
      f"{tv}{'F' if filt else ''}:{mode}")
  return "\n".join(f"{liq} / {where}: {', '.join(sorted(v))}"
                   for (liq, where), v in sorted(rows.items()))


if __name__ == "__main__":
  print(describe_options())
