---
name: simulate-protocol
description: Simulate an existing STAR protocol file, explain the results and errors in plain language, optionally show the visual simulation, and regenerate its notebook and checklist. Use when someone asks to test, check, simulate, visualise, or prepare a hand-off for a protocol that already exists.
---

# Simulate an existing protocol

1. Find the file (ask if ambiguous). It must follow the template structure (`PARAMS`,
   `build_deck`, `protocol`, `run_cli`). If it doesn't (e.g. an older script, or someone's own
   PyLabRobot code), offer to convert it to the structure first; don't run arbitrary scripts that
   might construct a real `STARBackend`. Read it first and refuse to run anything that talks to
   hardware.
2. If the user wants different parameter values for this run, edit `PARAMS` (and say so), or
   for a one-off check use `star_agent.runtime.run_protocol` with `params_with_overrides`.
3. Run `python <file>.py` from the repo root. Read `outputs/<name>/report.md` and `checklist.md`;
   the printable deck map is `outputs/<name>/deck_map.html`.
4. Explain:
   - PASSED/FAILED. For failures: what would have happened on the robot, in lab terms (e.g.
     "the tips would have run dry: well C3 only has 30 uL and the protocol takes 31.25 uL").
     Common errors are listed in `knowledge/plr_api.md`.
   - Each warning that matters.
   - Volume changes vs. what the protocol is meant to achieve.
   - Tips used, liquids to load.
5. Offer `--visualize` to watch it step by step in the browser.
6. Regenerate the notebook: `python -m star_agent.notebook <file>.py`.
7. If you fixed anything, say what and why, and offer `record-lesson` if it's something the
   agent should know next time.
