# Titan Jungle for Vector 06c

A playable 26-room stage demo built from the supplied map, sprite sheets and gameplay recordings. The 8080 game uses a RAM-disk back buffer, masked sprites and AY playback. It fits on one bootable floppy. Movement is timed against the recordings; collision heights, combat and inventory interactions are simplified for the target.

## Quick start on Windows

Run these commands from this folder in the prepared v6clang checkout:

```powershell
.\make.cmd                 # build\arcade.fdd
.\make.cmd run             # build and launch Devector
.\make.cmd test            # boot and play through the stage in v6emul
.\make.cmd anim-editor     # edit motion and sprite assignments
.\make.cmd screen-editor   # edit rooms, collisions and interactions
.\make.cmd test-editors    # run offscreen Qt checks
```

GNU Make on PATH can replace `.\make.cmd`. See [Windows build](design/plan.md#windows-build) for the compiler, assembler, disk tools, v6gel, FFmpeg and emulator prerequisites. Python dependencies are NumPy and Pillow for assets, msgpack for emulator tests, and PySide6 for the editors. Qt is not required to build the disk.

## First moves

Walk right to the opening ledge, press Down, then move left on the lower branch and press Down to reach the bridge. Walk left to the Holocube and press Down. Space advances the message. For the lower gap, keep holding Right while pressing Up or Space; Up alone grabs the ledge.

Use Left/Right to move, Right Alt to run, Up to climb, Down to drop or interact, Tab to fire and I to inspect inventory. See the [route and controls](design/plan.md#route-and-controls) and [documentation index](docs/README.md).

In combat, hold Down and tap a direction to roll. For a gun roll, hold Down + Tab first, then tap Left or Right. Keep Down + Tab held to resume crouched fire after the roll, even across a horizontal room exit. Pressing all three keys together instead aims and fires in place.