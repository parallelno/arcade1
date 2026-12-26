# Titan Jungle for Vector 06c

A playable 26-room stage demo built from the supplied map, sprite sheets and gameplay recordings. The 8080 game uses a RAM-disk back buffer, masked sprites and AY playback. It fits on one bootable floppy. Movement is timed against the recordings; collision heights, combat and inventory interactions are simplified for the target.

## Quick start on Windows

On Windows x64, run these commands from the Arcade1 repository root:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup-dev.ps1
# Supply the reference recording described below before building.
.\make.cmd                 # build\arcade.fdd
.\make.cmd run             # build and launch Devector
.\make.cmd test            # boot and play through the stage in v6emul
.\make.cmd anim-editor     # edit motion and sprite assignments
.\make.cmd screen-editor   # edit rooms, collisions and interactions
.\make.cmd test-editors    # run offscreen Qt checks
```

Setup needs internet access and the Windows-provided `curl.exe`, `tar.exe`, and PowerShell. It installs the pinned tools under `tools\local`, CPython under `.venv\python`, and Python packages into `.venv\env`. It does not need admin privileges, a system Python installation, or a separate v6clang checkout. Rerun setup to check or restore dependencies.

### Required local recording

Copy your original `The Quest for Identity - gameplay.mp4` into `ref\`. This 217 MiB input is not distributed with the repository or downloaded by setup. The asset generator samples exact frames, so a different recording is not interchangeable. The original's SHA-256 is `1B7C369C0B53BEB2CE63B4CA611290C3BBE3A6AC80A35E4085E765360F21F70A`:

```powershell
Get-FileHash -LiteralPath '.\ref\The Quest for Identity - gameplay.mp4'
```

The rest of the build inputs are tracked. A successful build writes the disk, ROM, and linker map to `build\`. Run both `.\make.cmd test` and `.\make.cmd test-editors` to validate the disk and editor workflow. See [Windows build](design/plan.md#windows-build) for details.

## First moves

Walk right to the opening ledge, press Down, then move left on the lower branch and press Down to reach the bridge. Walk left to the Holocube and press Down. Space advances the message. For the lower gap, keep holding Right while pressing Up or Space; Up alone grabs the ledge.

Use Left/Right to move, Right Alt to run, Up to climb, Down to drop or interact, Tab to fire and I to inspect inventory. See the [route and controls](design/plan.md#route-and-controls) and [documentation index](docs/README.md).

In combat, hold Down and tap a direction to roll. For a gun roll, hold Down + Tab first, then tap Left or Right. Keep Down + Tab held to resume crouched fire after the roll, even across a horizontal room exit. Pressing all three keys together instead aims and fires in place.