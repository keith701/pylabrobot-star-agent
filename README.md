# STAR protocol agent

An assistant, built on Claude Code, for creating and simulating **Hamilton STAR** protocols with
**PyLabRobot**. It can:

- **guide** you step by step through building a protocol (no coding needed), or **write** one
  from a description;
- **simulate** every protocol before it goes near the robot: running out of liquid, overfilling
  wells, missing tips, out-of-range settings and unsupported liquid/tip combinations are all
  caught;
- **hand off** a ready-to-run script, a Jupyter notebook, a printable deck map and a pre-run
  checklist for the person at the STAR;
- **learn** from feedback: shared lessons for the whole team (in git), personal preferences, and a
  library of approved protocols it reuses.

It never runs the real instrument. A person does that on the STAR PC, after the checklist.

## Getting started (development PC)

```powershell
git clone <this repo> C:\dev\pylabrobot-star-agent
cd C:\dev\pylabrobot-star-agent
pip install -e .            # installs PyLabRobot pinned to the tested commit
python -m pytest -q         # all templates should simulate cleanly
```

Then open the folder in Claude Code (desktop app, VS Code, or `claude` in a terminal) and ask, for
example:

- "Walk me through making a serial dilution protocol."
- "Write a protocol that adds 25 uL of assay buffer to every well of three 96-well plates with
  the 96 head."
- "Simulate protocols/drafts/my_protocol.py and show me it running."
- "That worked on the robot, but the DMSO dripped - remember to use ... next time."
- "Add our in-house 96-well plate to the labware."

## Layout

| | |
|---|---|
| `CLAUDE.md` | The agent's instructions |
| `.claude/skills/` | Workflows: `guided-protocol`, `write-protocol`, `simulate-protocol`, `record-lesson`, `approve-protocol`, `add-labware` |
| `knowledge/` | Hardware, deck, verified PyLabRobot API notes, liquid handling guide, **lessons**, STAR PC setup |
| `star_agent/` | Python helpers: deck, liquid classes, simulation runner, reports, notebooks |
| `star_agent/labware/` | Custom labware, one file per item - see its README to find or add labware |
| `protocols/templates/` | Serial dilution, plate replication, 96->384 reformat, reagent addition, normalisation |
| `protocols/drafts/`, `protocols/library/` | Work in progress; approved protocols |
| `outputs/` | Reports and checklists from the latest simulations (not committed) |
| `users/` | Personal preferences (not committed) |

## Writing your own protocols

Copy a template from `protocols/templates/` into `protocols/drafts/`, change `PARAMS`, and run it.
To find labware: `python -m star_agent.labware <search>` (our custom items and PyLabRobot's
library). Custom items are imported with `from star_agent.labware import <name>`; to add one, see
`star_agent/labware/README.md` or ask the agent.

## Running a protocol yourself

```powershell
python protocols/templates/serial_dilution.py               # simulate, write report + checklist
python protocols/templates/serial_dilution.py --visualize   # watch it in the browser
python -m star_agent.notebook protocols/templates/serial_dilution.py   # regenerate the notebook
```

On the STAR PC only (see `knowledge/star_pc_setup.md`):
`python <protocol>.py --hardware`. It simulates first, refuses if anything is wrong (failed
simulation, unverified labware), then asks you to type RUN.

## Status

- There is no fixed deck: each protocol lists what it needs and the layout is generated
  automatically (tips on the left, then sources, then final plates). The operator loads the deck
  from the printable `outputs/<protocol>/deck_map.html`.
- PyLabRobot is pinned to 1.0.0b1 (commit 705a812) and uses the mature `LiquidHandler` API.
