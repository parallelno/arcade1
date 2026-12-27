# Titan Jungle for Vector 06c

A playable 26-room stage demo built from the supplied map, sprite sheets and gameplay recordings. The 8080 game requires two 256 KiB RAM disks (ports `$10` and `$11`) and fits on one bootable floppy. Movement is timed against the recordings; collision heights, combat and inventory interactions are simplified for the target.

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

Walk off the opening cliff to fall onto the middle platform, or press **Down** at the edge to descend to the lower branch. Hold **Up** as you catch the railing or from the branch below its left edge to climb onto the middle platform. To reach the bridge, move left on the lower branch and press **Down**. Walk left to the Holocube, stop and hold **X**. **Space** advances the message. For the lower gap, run with **Right + X**, then press **Up** under the railing.

| Control | Gun holstered | Gun drawn |
| --- | --- | --- |
| **Z** (action 1) | Draw gun | Holster gun |
| **X** (action 2) | Hold while walking to run; hold at rest to interact | Fire |
| Left / Right | Walk or turn | Walk with gun. When crouched, press forward to roll; tap the opposite direction to turn or hold it to turn and roll. |
| Up | Jump straight up; hold near a ledge to catch and climb. While running, leap forward. | Stand up |
| **X + Up** from rest | Jump 60 pixels forward. At either edge of C1's upper gap, hold Up to catch the opposite ledge and climb. | Stand and fire |
| Down | Crouch, descend or release a ledge | Stay crouched until Up |

Keep **X** held to continue running after releasing the direction. A running leap covers 92 pixels and can catch a nearby ledge; hold Up to climb or press Down to let go. Both the upper and lower paths into the first combat room lead back out on the left. The upper-right exit also works in both directions. Release X between interactions. From D1 onward, tap **Down** at an open ledge to hang or hold it to drop. **Down + X** never passes through a platform. **I** inspects inventory. See the [route and controls](design/plan.md#route-and-controls) and [documentation index](docs/README.md).