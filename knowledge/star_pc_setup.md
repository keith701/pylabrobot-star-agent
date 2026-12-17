# Setting up the STAR PC to run hand-off protocols

> **Current state (2026-12-17): the STAR PC has PyLabRobot 0.2.2, not the 1.0.0b1 that the steps
> below install.** `star_agent` and the normal protocol files do not run on 0.2.2. Until that PC is
> upgraded, hand over a standalone file written for 0.2.2, for example
> `protocols/drafts/water_4_plate_column_fill_20261216_standalone.py` (simulated on 0.2.2, not yet
> run on the STAR). Before upgrading, check that nothing else on that PC needs 0.2.2.
>
> What differs in 0.2.2, as found converting that file:
>
> | 1.0.0b1 | 0.2.2 |
> |---|---|
> | `pylabrobot.legacy.liquid_handling` | `pylabrobot.liquid_handling` |
> | `pylabrobot.hamilton.star.liquid_classes.mapping` | `pylabrobot.liquid_handling.liquid_classes.hamilton.star` |
> | `hamilton_plate_carrier_L5_ac`, `hamilton_tip_carrier_L5` | `PLT_CAR_L5AC_A00`, `TIP_CAR_480_A00` |
> | `deck.assign_child_resource(carrier, track=7)` | `deck.assign_child_resource(carrier, rails=7)` |
> | `create_ordered_items_2d(..., name_prefix=name)` | leave out `name_prefix` |
>
> USB support is a separate part of the install: `pip install "pylabrobot[usb]==0.2.2"`.

Hand this to whoever sets up the PC connected to the STAR. Do it once; afterwards each hand-off
is just `git pull` and `python protocols/.../<name>.py --hardware`.

## Requirements

- Windows PC connected to the STAR by USB (the one VENUS runs on is fine).
- Python 3.14 (same as the development PC).
- Git, and access to this repository.

## Install

1. Clone this repository, e.g. to `C:\dev\pylabrobot-star-agent`.
2. In that folder:
   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -e .
   ```
   This installs PyLabRobot pinned to the same commit as the development PC (with USB support).
3. **USB driver** (from PyLabRobot's installation guide, "Using the USB interface" -> Windows).
   VENUS installs Hamilton's own driver; PyLabRobot needs **libusbK** instead:
   1. Install [Zadig](https://zadig.akeo.ie). Connect the STAR by USB; close VENUS and any other
      Hamilton software.
   2. In Zadig: Options -> List All Devices -> select **ML Star** -> choose **libusbK** ->
      Replace Driver -> Close.

   **While the libusbK driver is installed, VENUS cannot talk to the STAR.** To go back to VENUS:
   Device Manager -> libusbK USB Devices -> ML Star -> Driver -> Update Driver -> Browse my
   computer -> Let me pick from a list -> **Microlab STAR**. Agree this with whoever owns the
   instrument before switching.
4. Check the connection, with the STAR on, VENUS closed and the deck clear:
   ```powershell
   python -m star_agent.check_connection
   ```
   It asks you to type YES, then initialises the instrument (channels and the 96 head move).

## Every run

1. `git pull` to get the approved protocol.
2. Print `outputs/<protocol>/deck_map.html`, load the carriers and labware exactly as shown, and
   work through `outputs/<protocol>/checklist.md` (re-create both with a simulation run:
   `python protocols/library/<name>/protocol.py`).
3. Close VENUS.
4. `python protocols/library/<name>/protocol.py --hardware`. It simulates again, refuses if the
   simulation fails or custom labware is unverified, then asks
   you to type `RUN`.
5. Tell the agent how it went (it records lessons and can mark the protocol hardware-verified).

## Not yet confirmed

Whether this PC has PyLabRobot's USB support and the libusbK driver set up, whether it will be
upgraded from 0.2.2 to 1.0.0b1, and how the team wants to
switch between VENUS and PyLabRobot. Confirm and update this file.
