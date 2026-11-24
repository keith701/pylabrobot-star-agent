# Liquid handling guide

For the agent, and for explaining choices to scientists in plain language.

## Ask, every protocol

- **What liquid** is in each labware (water/buffer, DMSO, serum, ethanol, glycerol, ...)? It
  decides speeds, air gaps and volume corrections.
- **Volumes** per well, and how much is loaded at the start.
- **Which labware** (exact plate/reservoir), and is it already defined (PyLabRobot or
  `star_agent/labware.py`)?
- **Can tips be reused?** Only when they touch the same liquid and never touch another sample.
- **Mixing** after dispense? How many cycles, what volume?

## Dispense modes (`mode=` in `star_agent.liquids`)

| mode | VENUS name | plain language | use for |
|---|---|---|---|
| `jet_empty` | DispenseJet_Empty | squirts from above the well and empties the tip | adding reagent to wells without touching them; reusing tips |
| `surface_empty` | DispenseSurface_Empty | dispenses at the liquid surface and empties the tip | small volumes, into existing liquid, before mixing |
| `jet_part` | DispenseJet_Part | squirts part of the tip's contents | multi-dispense (aliquoting) |
| `surface_part` | DispenseSurface_Part | partial dispense at the surface | multi-dispense of small volumes |

Use the same liquid and mode for an aspirate and the dispense after it.

## Liquid names

`water`, `buffer`, `pbs`, `media` -> Hamilton **water** classes (the STAR has no separate buffer
classes; this is standard practice, but confirm with the user for viscous or foaming buffers).
`dmso`, `ethanol`, `serum`, `plasma`, `glycerol`, `glycerol 80%`, `methanol`, `acetonitrile`,
`octanol`, `blood`, `chloroform` map to their own classes.

## Which combinations exist (tips 50/300/1000, F = filter)

Run `python -m star_agent.liquids` for the authoritative list. Highlights:

- **Water**: everything on the 8 channels and the 96 head, except no `jet_part` for 50 uL
  non-filter and no `surface_part` for 50 uL tips on the channels.
- **DMSO**: almost everything on both. 50 uL tips have no `surface_part`; 96 head 1000 uL has no
  `surface_part`.
- **Serum**: 8 channels with 50/300/1000 (filter and non-filter, some modes missing). 96 head
  **only 300 uL non-filter** tips.
- **Ethanol**: most on the channels; 96 head without 50 uL filter or 1000 uL filter.
- **Glycerol 80%**: 96 head `surface_empty` only.
- **Plasma**: 8 channels, 300 uL non-filter only. **PBS** has a single class (300 uL non-filter,
  `surface_part`); otherwise use water.

When a combination does not exist, `NoLiquidClassError` lists what does. Offer the user the
choices (different tip, different mode, or treat the liquid as water) - don't pick silently.

## Tips

- Stocked: 50, 300 and 1000 uL, filter and non-filter; the 96 head uses the same racks.
- Choose the smallest tip that holds the volume with ~10 % spare (`tip_volume_for`). Keep mix
  volumes below ~80 % of the tip.
- Filter tips by default when samples could contaminate the channels (biological material,
  volatile solvents). Ask.

## Mixing and liquid class choice

- No team default for mix speed yet: ask, and record the answer as a lesson. The templates use
  100 uL/s on the 8 channels and 50 uL/s on the 96 head as placeholders.
- The liquid class follows the liquid in the tip: DMSO stock stamped into aqueous buffer uses the
  DMSO class. Mention this to the user.

## Dead volume

The simulator only models what the protocol takes. The checklist tells the operator how much
the protocol takes from each reservoir; they must add their usual dead volume (record known dead
volumes as lessons once the team agrees them).

## Accuracy limits

Transfers below ~1 uL are unreliable; below ~5 uL use 50 uL tips. Larger than a tip holds:
`split_volume` into several transfers.
