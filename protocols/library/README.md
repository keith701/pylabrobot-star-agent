# Approved protocol library

Protocols that someone has confirmed work. The agent uses these as examples when writing new
protocols, so only approved work goes here (via the `approve-protocol` skill).

Each protocol has its own folder:

```
protocols/library/<name>/
  protocol.py      # source of truth
  protocol.ipynb   # generated from protocol.py
  README.md        # what it does, status, who approved it, notes from runs
```

Status levels (in README.md and the protocol docstring):

- **simulation-verified**: passes simulation and the requester checked the report.
- **hardware-verified**: ran on the real STAR and the operator confirmed the result.

`tests/test_templates.py` simulates every `protocols/library/*/protocol.py`, so a change to
`star_agent/` that breaks an approved protocol fails the tests.
