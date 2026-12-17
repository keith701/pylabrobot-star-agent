# Our Hamilton STAR

Source of truth for code is `star_agent/config.py`; keep the two in step.

| | |
|---|---|
| Model | Hamilton Microlab STAR (54-track deck) |
| Pipetting channels | 8 independent 1000 uL channels |
| Multi-probe head | CoRe 96 head |
| Plate handling | **None** - no iSWAP, no CoRe gripper. Protocols never move plates; any plate move is a manual step on the checklist. |
| Integrated devices | None declared |
| Tips stocked | 50, 300, 1000 uL; filter and non-filter; 96 head uses the same racks |
| Software on the STAR PC | VENUS, and PyLabRobot 0.2.2 (reported by Keith Woodley, 2026-12-17). USB support and driver not yet confirmed (see `star_pc_setup.md`). No access to Claude. |
| PyLabRobot on the dev PC | 1.0.0b1 at commit 705a812. **Not the same as the STAR PC**: `star_agent` and its protocols do not run on 0.2.2, so a hand-off needs a standalone 0.2.2 file (see `star_pc_setup.md`) |

## Not yet known (ask when relevant, then update this file)

- Autoload installed?
- Channel firmware / any channels with known issues
- Whether VENUS carrier position numbering matches PyLabRobot's (PLR counts from the front)
