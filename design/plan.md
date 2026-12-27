# Vector 06c gameplay demo

Times below refer to [gameplay01.mp4](../ref/gameplay01.mp4). The
[second recording](<../ref/The Quest for Identity - gameplay.mp4>) shows
the code at 6 s, pickup at 11 s and lower stunbot at 47-49 s. The
[walkthrough](<../ref/The Quest for Identity -  Walkthrough.txt>) supplies
the route, object dependencies and enemy types. All 26 nonblank map cells
are on one FDD. The playable stage ends at the C5 pit, not New Washington.

## Route and controls

| Video | Demo |
| --- | --- |
| 2-10.5 s | Walk right to the end of the first platform. Press Down to descend, catch the next ledge, swing and land. Walk left off the lower edge or press Down near it. |
| 12-15 s | On the bridge screen walk left to the Holocube. Down shows the pickup; Space opens the message. |
| 42-71 s | Space advances the static green replay and dialogue pages. M pauses/resumes the AY track during the message. |
| 74-82 s | Jump up from the high bridge platform. Keep holding Right in the lower passage and press Up or Space as you run under the railing. Continue right across the gap. Up without Right grabs the railing instead. |
| 84-89 s | Hold Down and Tab to shoot the lower stunbot from a crouch. Only hits during arm deployment count. Down plus Left or Right without Tab rolls in the combat room. |
| 90-96 s | Move right to the end of the bridge above you. Hold Up to catch and climb. Walk left and repeat. |
| 96-104 s | Face right and crouch-fire at the upper stunbot. Run and jump right, hold Up after catching the rim, and exit right. |

Left/right move and turn. Hold Right Alt (Vector PS) to run.
Space jumps; Up jumps away from climb points.
Down drops from a hang. Tab fires. The [guide](../ref/Guide.txt) specifies
four shields and stunbot self-destruction on contact. The demo uses one
exposed-arm hit per bot. Keyboard bindings, roll travel, patrol and arm
timing, retry after four hits and returning to the opening are adaptations.
There are no added story, victory or defeat cards.

## Motion timing

The [jump and fall clip](<../ref/The Quest for Identity - jump and fall.mp4>)
is 30 fps. Track the feet at 256 x 192 and scale vertical distances by
256/192. Movement uses v6gel's 50 Hz interrupt counter rather than assuming
each rendered frame takes the same time.

| Reference | Vector target |
| --- | --- |
| Walk, frames 538-598 | 48 horizontal pixels in 100 display frames |
| Standing jumps, frames 375-396 and 476-497 | 32 frames of preparation, 33 lines of rise, 36 frames airborne, 40 frames of recovery if idle |
| Drop to the bridge, around 35 s | About 20 frames per 82-line storey |
| Pull-up, frames 1239-1309 | About 114 frames after starting to pull |

The longer gameplay recording supplies the sprint and upper C1 leap
around 54-57 s. Sprint targets 180 horizontal pixels/second. Direction
plus jump launches immediately; the standing jump bends the knees first.

The six sprint poses advance on the 50 Hz clock independently of render
cost. The default hold is three ticks. The [guide](../ref/Guide.txt)
describes a gun roll from crouched fire into an adjacent room. The Vector
adaptation advances four pixels per roll pose, retains the phase through
horizontal loading, and cancels the roll on losing floor support.
The B1 and C5 moving jumps retain enough horizontal travel to clear the
gaps. The IRQ handler records both keyboard scans at 50 Hz. Gameplay consumes
pending samples before composing the latest state; room loads and scripted
sequences reset the clock. Walk and sprint show two-pixel half-steps while
collision anchors remain four-pixel aligned. Jump curves are interpolated
at build time for each tick. Combat timers advance every three ticks.

## Beyond C1

From D1 onward, press **Enter** at a label to pick up, use, give or
activate the indicated object. Release before the next interaction.
**I** cycles carried items and shield count. **Down + Space** drops one
platform (release on the way down); hold **Up** alone to climb. Stand
near the destination platform horizontally before climbing. To shoot
left or right, hold Down + Tab and the direction together. Stay low
until any incoming shot has passed. Down + direction without Tab rolls.

| Rooms | Route |
| --- | --- |
| D1 | Walk left from the upper entrance to return to C1. Shoot across the gap. Walk right off the short branch to fall to the middle shelf, then off its right end to the bottom. Alternatively tap Down at either right lip to hang, then Up to climb back or Down to release. Clear the lower mutant. Walk off the bottom-left edge into D2, or press Enter at the door. |
| D2, C2 | Go left on the top level for the stone. Return right and use it at the D2 sensor. Drop, clear both enemies, take the cartridge and descend to the lift. |
| D3, E3, F3 | Drop twice, fight and head right along the ground. Keep moving over the flashing mine. Use the lift and the generator to charge the cartridge. Descend and return to D3. |
| C3, B3, B2 | Climb to the middle, go left, use the cartridge lock and shoot the stunbot. Cross the energy bridge. Take the B3 lift, then activate the B2 lift and head left. |
| A2, A1, A3 | Use the stone at the middle sensor, collect the teleporter to the left. The upper lift visits optional A1. Descend to the bottom lift and enter A3. Drop and save at the left terminal. |
| B3 through F2 | Head right, climbing to the middle in B3. Descend in D3, then climb twice in E3. Take the upper exit to E2. Activate the lower sensor on the right, use the left lift twice, head right, drop and fight. Give the man the teleporter and press Enter again for the ID. |
| B4, C4, D4, E4, F4 | Retrace the route to B3. Drop and use the lower-left exit. Recharge on B4's middle level. Clear the floor, go right and climb to the C4 switch. Collect 100 credits in D4, the key and 50 in E4, and 500 above the generator in F4. Return left, rolling under E4's sentry. |
| A4, A5, B5 | Climb twice in B4 and exit left. Use the upper lock, drop, shoot and use the card lock. Go down from the lower-left exit. Drop to the A5 sensor and use the stone to trigger the gun. Descend and continue right past the acid. |
| C5, D5 | Climb in B5 and enter C5. Exchange the credits with the old man. Walk into the pit with the belt to finish. For the optional D5 generator, jump right from the lip instead, then return left. |

[screens.json](../src/screens.json) defines room spans, exits, encounters and
interaction points. [animation.json](../src/animation.json) defines motion and
sprite assignments. The [Qt editors](../docs/README.md) edit these inputs;
[stage.h](../src/stage.h) handles inventory, interactions and checkpoints.
The A3 save is in memory only. After
death it restores inventory, puzzle flags and kills; before saving, the
current room retries. Finishing clears progress and reopens B1.

This is a condensed adaptation: three principal floor heights rather
than pixel collision, contextual item use instead of a selection menu,
stone/sensor actions instead of free throwing, and simplified lifts,
locks, hazards, NPC exchanges and enemy patterns. A1 and D5 are short
optional visits. The stage uses item labels rather than additional movies.
The original music approximation remains limited to the Holocube.

## Asset and playback plan

1. [assets.py](../src/assets.py) slices 256 x 224 rooms from the Titan Jungle
   sheet, scales to 256 x 256 and encodes four planes using a 16-color
   Vector palette. Walking, crouching, shooting and rolling use masked
   character cells. Stunbots and explosions use the Small Robot sheet.
   The pickup label uses the supplied font. Mirror and pre-shift frames
   for the 8080. The two colored shots come from 86.05 s. The
   opening descent uses selected poses from 4.2-7.45 s, not every frame.
2. Replace the animated cinematic with stills sampled at 42, 46.5, 50,
   55, 62 and 69 s. Preserve the recorded lettering and portrait using
   a separate green palette; do not write new dialogue.
3. Use the audio at 46-71.6 s for the Holocube only. Track persistent
   peaks over 200 ms windows, map them to three AY voices at 50 Hz and
   compress 14 streams with classic ZX0 (256-byte window). Playback
   loops while reading and stops on exit. Timer effects use short
   windows at 79.6, 85.72, 86.02 and 87.66 s. These are approximations
   of the recorded mix, not isolated instruments or lossless playback.
4. Package the boot ROM and named resources with v6fdd. Use v6gel's
   native loader. Blank the palette and stage compressed rooms in VRAM;
   `dzx0_rd` decodes into the clean bank. Small dialogue pages use a
   separate 2 KiB buffer and `dzx0` to keep AY interrupts running.
   [pack.py](../src/pack.py) keeps the original editor sheets off the floppy.
   It crops the sprites, adds walk/run shifts 2 and 6, and packs column
   streams into six files on one RAM disk. ACT0 uses bank 3 at $8000,
   ACT1 uses bank 2 at $A000, and ACT2-5 use banks 0-3 at $0400. Bank 2
   retains AY playback at $8000. Staged loads stop before $E000, leaving
   the last video plane visible for the seven-step music and sprite bar.
   [compose.asm](../src/compose.asm) restores changed rectangles from bank 0
   into bank 1, redraws affected layers in order and merges overlapping
   old/new blits. Presentation does not wait for another interrupt. Stack
   reads keep the last word in BC for IRQ recovery.
5. [test.py](../src/test.py) boots the FDD through the v6emul CLI with
   Devector firmware, drives the keyboard, compares RAM banks, message
   pages and decoded AY registers, and exercises retry and replay. It also
   uses `--keystrokes` (v6emul 4feecaa) to verify the lower-right landing
   with both a held Up and a short Space press while running right.
   The full IPC walkthrough checks each loaded background, tries the
   D2 lock before obtaining the stone, deliberately dies on a mine after
   saving, revisits rooms, trades the credits, visits D5 and exits via C5.

## Windows build

Follow the [Windows quick start](../README.md#quick-start-on-windows) to set up
the tools and supply the local recording. [setup-dev.ps1](../scripts/setup-dev.ps1)
is the source of truth for tool versions and archive checksums. It builds
v6asm and v6fdd from a pinned revision to get v6fdd's stock-firmware `--boot`
support; Python packages are pinned in [requirements-dev.txt](../scripts/requirements-dev.txt).

Use `.\make.cmd` to build `build\arcade.fdd`, or `.\make.cmd -B` to regenerate
all build outputs. The build checks that `__bss_end` is below `$7C00` to
leave room for the stack. `.\make.cmd test` runs the stock-firmware boot and
game walkthrough in v6emul; `.\make.cmd test-editors` runs Qt offscreen and
does not open a window. `.\make.cmd run` opens Devector for manual play.

For manual stock firmware boot hold F1+F2 during F11, then release
and press F12 after loading.
