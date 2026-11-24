# Lessons

Rules the team has taught the agent. The agent reads this file at the start of every session, and
these rules override its defaults and the templates. Add to it only through the `record-lesson`
skill (the agent shows the exact text and asks before saving). Anyone may approve their own lessons.

Keep each lesson short, specific and testable. If a lesson turns out to be wrong, don't delete it:
mark it `SUPERSEDED by Lnnn` and add the corrected one, so the history is clear.

Format:

```
## Lnnn - short title
- Rule: what to do (or never do), concretely.
- Why: what went wrong or what was learned.
- Applies to: which protocols / liquids / labware / hardware.
- From: who, date, source (user feedback | simulation | hardware run).
```

---

## L001 - 96 head reservoirs must be plate-footprint
- Rule: when the 96 head aspirates from a reservoir, use an SBS-footprint single-well reservoir
  (e.g. `agenbio_1_troughplate_100mL_Fl`) on a plate carrier, never a 200 mL trough on a trough
  carrier.
- Why: the simulator refuses it ("Container too small to accommodate 96 head"); the tips do not
  fit in the trough.
- Applies to: every 96-head protocol that takes liquid from a reservoir.
- From: agent setup, 2026-11-24, simulation.

## L002 - Always state the liquid class
- Rule: every aspirate/dispense passes the liquid through `star_agent.liquids`; ask the user what
  the liquid is.
- Why: the STAR backend silently uses water settings otherwise, which is wrong for DMSO, serum,
  glycerol, etc.
- Applies to: all protocols.
- From: agent setup, 2026-11-24, PyLabRobot source.
