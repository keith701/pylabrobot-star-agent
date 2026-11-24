---
name: approve-protocol
description: Promote a working draft protocol into the approved library (protocols/library/) so it becomes an example for future protocols, or upgrade an approved protocol to hardware-verified after a real run. Use when someone says a protocol worked, is final, or should be saved for reuse.
---

# Approve a protocol

## 1. Check it qualifies

- It simulates cleanly now: `python protocols/drafts/<name>.py` -> PASSED. Read the report.
- Ask which level applies:
  - **simulation-verified**: the requester has checked the simulation report and is happy.
  - **hardware-verified**: it has run on the real STAR and the operator confirmed the result.
    Ask what was checked (volumes measured? visual check?) and anything that went wrong.
- Anything that went wrong on hardware is a lesson first (`record-lesson`), fixed and
  re-simulated before approval.

## 2. Move it into the library

```
protocols/library/<clean_name>/protocol.py     # moved from drafts, date suffix dropped
protocols/library/<clean_name>/protocol.ipynb  # regenerate: python -m star_agent.notebook ...
protocols/library/<clean_name>/README.md
```

Update the docstring `Status:` line. README.md contains: what it does (numbered steps), status,
approved by (name) and date, liquids/labware/tips, parameters people usually change, and a
"Run history" list (date, who, outcome, notes). If the protocol is already in the library, just
update status and add to the run history.

Check `PARAMS["worklist"]`-style relative paths still resolve after the move (copy any data files
into the protocol's folder and update the path).

## 3. Verify and commit

- `python protocols/library/<clean_name>/protocol.py` -> PASSED.
- `python -m pytest -q` (the test suite simulates every library protocol).
- Show the user the README, then offer to commit (`Approve protocol <name> (<status>)`) and push.
