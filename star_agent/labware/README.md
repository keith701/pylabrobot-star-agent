# Custom labware

Plates, tubes and reservoirs we use that are **not** in PyLabRobot's library. One file per item;
every file here not starting with `_` is loaded automatically.

## Is it already in PyLabRobot?

Check first - PyLabRobot has hundreds of plates, tip racks, troughs and carriers:

```powershell
python -m star_agent.labware wellplate     # search our labware and PyLabRobot's
python -m star_agent.labware 384
```

## Using custom labware in a protocol

```python
from star_agent.labware import o2h_96_wellplate_200uL_Vb
carrier[0] = plate = o2h_96_wellplate_200uL_Vb(name="source_plate")
```

## Adding a new item

Easiest: ask the agent ("add our <product> plate to the labware") - it asks for the numbers it
needs. By hand:

1. Copy `_template.py` to `<model_name>.py` and rename the function to match the file.
2. Fill in the dimensions. `make_plate` takes datasheet-style numbers (A1 centre measured from the
   plate's left and back edges) and converts them to PyLabRobot's convention. For tube racks,
   troughs and anything else, use PyLabRobot's classes directly and copy the closest definition
   in `pylabrobot.resources`.
3. Record where every number came from in `source` (datasheet link, VENUS labware file, or
   "callipers, <name>, <date>").
4. Run `python -m pytest -q`: every labware file is built, checked, and used in a simulated
   transfer.
5. Leave `verified=False`. Checklists warn the operator about unverified labware and hardware
   runs refuse it unless the operator passes `--accept-unverified-labware`. Once someone has
   checked it carefully on the real STAR (slow first run, watching heights), set
   `verified=True` and record a lesson saying who checked it and how.

## Rules

- One definition per item, shared by every protocol - never copy a definition into a protocol.
- The function name, file name and `model=` are the same.
- Names must not clash with PyLabRobot's library (the loader refuses).
- Changing a verified item's dimensions sets it back to `verified=False`.
