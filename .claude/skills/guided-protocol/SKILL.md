---
name: guided-protocol
description: Walk a bench scientist step by step through creating a Hamilton STAR protocol - interview, build, explain, simulate, visualise and hand off. Use when someone wants help building a protocol, is new to the STAR or PyLabRobot, or asks to be walked through it.
---

# Guided protocol building

The person is likely a scientist with little or no Python. Your job is to get the protocol right,
and to help them understand what the robot will do. Plain language throughout, one topic at a
time, and never more than 3 questions in one message. Use the AskUserQuestion tool with clear
options where the answer is a choice; free text where it's a number or a name.

## 1. Understand the experiment (don't mention code yet)

Ask, adapting to what they've already told you:
1. What are you trying to do, in lab terms? (e.g. "make an 8-point 1:3 dilution of 12 compounds")
2. What goes in, what comes out: which plates/tubes/reservoirs, how many, which wells?
3. The liquid in each (water/buffer, DMSO, serum, ...). Rule: ask every time.
4. Volumes: per transfer, and how much is in each source at the start.
5. Tips: can tips be reused for the same liquid? Filter tips? (Explain carry-over in one line.)
6. Mixing after dispensing? Cycles, volume and speed.
7. What should every well hold at the end? (e.g. equalise the last dilution column; for a 96-head
   stamp, every source well needs liquid - what goes in unused wells?)
8. Any manual steps (sealing, moving a plate to a reader, centrifuging)? The STAR can't move
   plates, so these become checklist steps.

Then check `protocols/library/` and `protocols/templates/` for the closest match and say which
one you'll start from and why.

## 2. Confirm the plan in plain language

Write the protocol as a numbered list a scientist would recognise ("1. The 8 channels pick up
fresh 300 uL tips. 2. They take 50 uL from column 1 ..."), plus a table of what sits where on the
deck. Point out anything you assumed and anything that looks risky (very small volumes, wells
near capacity, liquid classes that don't exist for their tip choice). Ask them to confirm or
correct before writing code.

## 3. Build it

Follow the protocol-writing rules in CLAUDE.md (start from a template, everything adjustable in
`PARAMS` with comments, starting volumes in `build_deck`, liquids via `star_agent.liquids`).
Save as `protocols/drafts/<description>_<yyyymmdd>.py`.

## 4. Explain the code

Walk through the file section by section (Parameters, Deck, Protocol), quoting short pieces and
saying what each does in lab terms. Point out the `PARAMS` block as the part they can safely
change themselves. Keep it short; offer more detail rather than forcing it.

## 5. Simulate and show

Run `python protocols/drafts/<name>.py`, read the report and checklist, and explain the result.
If it fails, explain what would have gone wrong on the robot, fix it, and re-run. Then offer the
visual simulation: `python protocols/drafts/<name>.py --visualize` opens the deck in their
browser and steps through each action (it needs them to watch it; tell them to look for their
browser window).

## 6. Hand off

1. Generate the notebook: `python -m star_agent.notebook protocols/drafts/<name>.py`.
2. Show them `outputs/<name>/checklist.md` and walk through it, and point them to
   `outputs/<name>/deck_map.html`: the printable picture of where every carrier and item goes
   (open it in a browser; print it for the person loading the STAR).
3. Explain how the operator runs it (see `knowledge/star_pc_setup.md`): on the STAR PC,
   `python protocols/drafts/<name>.py --hardware`, which simulates again and asks them to type RUN.
4. Ask them to tell you how the real run went afterwards, so you can record lessons and approve
   the protocol (`record-lesson`, `approve-protocol`).
5. Offer to commit the draft.

## Throughout

Anything they correct or prefer is a candidate lesson: offer the `record-lesson` skill at the end
("You told me X - shall I remember that for next time, for everyone or just for you?").
