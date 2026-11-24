---
name: write-protocol
description: Write a Hamilton STAR PyLabRobot protocol from a description, simulate it until it passes, and produce the notebook and operator checklist. Use when someone describes a protocol and wants it written (prompt mode), or asks to modify an existing protocol.
---

# Write a protocol from a description

## 1. Read before writing

- `knowledge/lessons.md` (if not read this session), `knowledge/plr_api.md`,
  `knowledge/liquid_handling.md`.
- The closest template in `protocols/templates/` and anything similar in `protocols/library/`.

## 2. Close the gaps - ask, don't assume

List what the description doesn't say and ask for it in **one** message (use AskUserQuestion for
choices). Always required: liquid type(s), volumes, labware, starting volumes, tip type and
whether tips may be reused (including for diluent/reagent fills), mixing (cycles, volume, speed),
and the final state of every well (e.g. equalise the last dilution column? what goes in wells a
96-head stamp would otherwise aspirate from empty?). When liquids differ between source and
destination (DMSO into buffer), the liquid class follows what is in the tip - say so. If the user
says "just use sensible defaults", you may - but
list every default you chose in your summary, clearly marked.

Refuse to design around plate moves: this STAR has no iSWAP/gripper; make them manual checklist
steps.

## 3. Write it

Follow the protocol rules in CLAUDE.md. Save to `protocols/drafts/<description>_<yyyymmdd>.py`
(or edit the existing draft if asked to modify one). Put validation of user inputs in
`build_deck`/a `plan()` function (raise `ValueError` with a plain explanation) so bad
parameters fail before anything is "pipetted".

## 4. Simulate until it passes

```
python protocols/drafts/<name>.py
```

Read `outputs/<name>/report.md` and `checklist.md` every time. On failure, find the cause, fix it,
re-run. Don't "fix" by inflating starting volumes, disabling tracking, or catching exceptions -
if the real fix changes the experiment (more liquid, different tips), ask the user. Check the
volume table against the intended outcome (e.g. every destination well ends at the final volume)
and say what you checked. Read and report every warning.

If you had to work out how some PyLabRobot call behaves, add the verified finding to
`knowledge/plr_api.md` and tell the user.

## 5. Hand off

1. `python -m star_agent.notebook protocols/drafts/<name>.py`
2. Summarise for the user: what the protocol does (numbered steps), assumptions/defaults you
   chose, simulation result and what you checked, the deck table, liquids to load, tips needed,
   any manual steps, and where the files are (`.py`, `.ipynb`, checklist).
3. Point them to `outputs/<name>/deck_map.html` (printable deck layout for the operator).
4. Offer: visual simulation (`--visualize`), committing the draft, and - after a real run -
   `record-lesson` / `approve-protocol`.
