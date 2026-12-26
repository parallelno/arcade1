# Titan Jungle documentation

| Contents | What to look up |
| --- | --- |
| [Project introduction](../README.md) | Quick start and first moves |
| [Windows build](../design/plan.md#windows-build) | Toolchain, floppy creation, boot and tests |
| [Controls and opening route](../design/plan.md#route-and-controls) | Holocube, platform jumps and combat |
| [Stage walkthrough](../design/plan.md#beyond-c1) | Quest order, checkpoint, backtracking and final pit |
| [Animation editor](anim_editor.md) | Playback, timing, motion, sprite pairs and contact bounds |
| [Screen editor](screen_editor.md) | Collision overlays, links, enemies, quests and hazards |
| [Motion measurements](../design/plan.md#motion-timing) | Reference timing and target behavior |
| [Graphics and audio](../design/plan.md#asset-and-playback-plan) | Asset conversion, memory and playback |

## Editing workflow

Follow the [Windows quick start](../README.md#quick-start-on-windows) to install the local Python environment and provide the reference recording. Run the editor targets from the project root so Make prepares the native graphics. After editing, save with **Ctrl+S**, rebuild with `.\make.cmd` and launch with `.\make.cmd run`. Restart the emulator to pick up the new disk.

The editors validate and atomically replace their own JSON file. They refuse to overwrite external changes. Reopen to reload. Back up the JSON before experimenting; closing with **Discard** only drops unsaved changes. [The exporter](../scripts/project.py) validates both files again during the build. Do not edit generated headers or tables in the build directory.

Run `.\make.cmd test-editors` for Qt checks using temporary saves. `.\make.cmd test` tests the real disk with keyboard input. Its expected positions and timings describe the supplied configuration, not arbitrary custom levels.