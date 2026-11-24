"""Check that this PC can talk to the STAR through PyLabRobot. For the STAR PC only.

    python -m star_agent.check_connection

Initialises the instrument (channels and the 96 head move), so the deck must be clear. Asks the
operator to type YES first. The agent must never run this.
"""

import asyncio


async def main() -> None:
  from pylabrobot.legacy.liquid_handling.backends.hamilton.STAR_backend import STARBackend

  backend = STARBackend()
  await backend.setup()
  print("Connected to the STAR and initialised.")
  await backend.stop()


if __name__ == "__main__":
  print("This connects to the real STAR and initialises it: channels and the 96 head will move.")
  print("Close VENUS and clear the deck first.")
  if input("Type YES to continue: ").strip() == "YES":
    asyncio.run(main())
  else:
    print("Cancelled.")
