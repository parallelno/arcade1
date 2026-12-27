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
| 12-15 s | On the bridge screen walk left to the Holocube. Stop and hold X to show the pickup; Space opens the message. |
| 42-71 s | Space advances the static green replay and dialogue pages. M pauses/resumes the AY track during the message. |
| 74-82 s | Jump up from the high bridge platform. Run with Right + X in the lower passage and press Up under the railing to leap across the gap. Up alone near the railing grabs it instead. |
| 84-89 s | Draw with Z, tap Down, then hold X to shoot the lower stunbot. Only hits during arm deployment count. Press forward to roll from crouch. The opposite direction turns first and starts a roll after nine held ticks. |
| 90-96 s | Holster with Z and move right to the end of the bridge above you. Hold Up to catch and climb. Walk left and repeat. |
| 96-104 s | Face right, draw and crouch-fire at the upper stunbot. Holster, run right with X and press Up to clear the gap. Alternatively, use X + Up from rest near either edge and hold Up to climb the opposite rim. |

Left/right move and turn. Unarmed, hold X while walking to run, then
press Up to leap. Up alone jumps away from climb points. Down releases
a hang. With the gun drawn, Down latches crouch and Up stands; X fires.
The [guide](../ref/Guide.txt) specifies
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
around 54-57 s. Sprint targets 52 horizontal pixels/second. Up alone
uses the same vertical jump when walking or standing. From rest, X + Up
uses the same wind-up and travels 60 pixels in 30 airborne ticks, unlike
the 92-pixel running leap. Grounded climbs use the vertical jump through
the apex, reach for the lip over five ticks, then hang or pull up.
Already airborne catches and downward grabs skip the jump.
In C1 both directions use the normal running arc. If a forward jump or
running leap ends in the upper gap within 20 pixels of the facing lip,
the runner descends into a hang instead of falling to the middle floor.

B1 shares both right-hand landings before and after the Holocube. C1
connects to B1 at heights 10 and 174 on the left, and D1 at height 174
on the right. Crossing preserves the floor, shields and defeated enemies.
Running off B1's middle ledge lands on the lower branch. Falling through
the gap between the lower platforms continues at the same X onto the
small upper platform in B2. The C1 pillar blocks walking, rolling and
jumping below the top platform.

Eight walk and twelve sprint poses advance on the 50 Hz clock independently
of rendering. Each sprint pair shares five ticks by default. The [guide](../ref/Guide.txt)
describes a gun roll from crouched fire into an adjacent room. The Vector
adaptation advances four pixels per roll pose, retains the phase through
horizontal loading, and cancels the roll on losing floor support.
The B1 and C5 running leaps retain enough horizontal travel to clear the
gaps. The IRQ handler records both keyboard scans at 50 Hz. Gameplay consumes
pending samples before composing the latest state; room loads and scripted
sequences reset the clock. Walk and sprint show two-pixel half-steps while
collision anchors remain four-pixel aligned. Jump curves are interpolated
at build time for each tick. Combat timers advance every three ticks.

## Beyond C1

From D1 onward, stop and hold **X** with the gun holstered at a label to pick up, use, give or
activate the indicated object. Release before the next interaction.
**I** cycles carried items and shield count. Tap **Down** at an open
cliff to hang. Hold **Down** to release or **Up** to climb back.
Pressing **X** while crouched never drops through a solid floor. Stand
near the destination platform horizontally before climbing. To shoot
left or right, draw the gun and press Down + X and the direction together.
Stay low until any incoming shot has passed. To roll instead, crouch first
and then press a direction. Holding X resumes fire after the roll.

| Rooms | Route |
| --- | --- |
| D1 | Walk left from the upper entrance to return to C1. Shoot across the gap. Walk right off the short branch to fall to the middle shelf, then off its right end to the bottom. Alternatively tap Down at either upper lip or the middle shelf's right edge to hang, then Up to climb back or Down to release. Clear the lower mutant. Walk off the bottom-left edge into D2, or use X at the door. |
| D2, C2 | Go left on the top level for the stone. Return right and use it at the D2 sensor. Drop, clear both enemies, take the cartridge and descend to the lift. |
| D3, E3, F3 | Drop twice, fight and head right along the ground. Keep moving over the flashing mine. Use the lift and the generator to charge the cartridge. Descend and return to D3. |
| C3, B3, B2 | Climb to the middle, go left, use the cartridge lock and shoot the stunbot. Cross the energy bridge. Take the B3 lift, then activate the B2 lift and head left. |
| A2, A1, A3 | Use the stone at the middle sensor, collect the teleporter to the left. The upper lift visits optional A1. Descend to the bottom lift and enter A3. Drop and save at the left terminal. |
| B3 through F2 | Head right, climbing to the middle in B3. Descend in D3, then climb twice in E3. Take the upper exit to E2. Activate the lower sensor on the right, use the left lift twice, head right, drop and fight. Give the man the teleporter and press X again for the ID. |
| B4, C4, D4, E4, F4 | Retrace the route to B3. Drop and use the lower-left exit. Recharge on B4's middle level. Clear the floor, go right and climb to the C4 switch. Collect 100 credits in D4, the key and 50 in E4, and 500 above the generator in F4. Return left, rolling under E4's sentry. |
| A4, A5, B5 | Climb twice in B4 and exit left. Use the upper lock, drop, shoot and use the card lock. Go down from the lower-left exit. Drop to the A5 sensor and use the stone to trigger the gun. Descend and continue right past the acid. |
| C5, D5 | Climb in B5 and enter C5. Exchange the credits with the old man. Walk into the pit with the belt to finish. For the optional D5 generator, run right with X and press Up at the lip instead, then return left. |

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
   [Mutant cells](../src/mutant.png) are masked from the supplied D1 recording:
   four rows of four 20x44 indexed poses, transparent index 16. The first
   cell occupies the native world slot. The others are mirrored and shifted
   at build time. Mutants hold position, fire on deployment update six,
   and fall eight pixels away from the player on the second hit.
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
   separate 2 KiB buffer and `dzx0` to decode directly into VRAM while AY
   interrupts run. The pickup decodes in place with its final 1 KiB saved
   in that buffer. Neither path touches either gameplay back buffer.
   [pack.py](../src/pack.py) keeps the original editor sheets off the floppy.
   It crops the sprites, adds walk/run shifts 2 and 6, and packs column
   streams indexed by 16-bit frame IDs. The compositor and blitter share
   one size byte per frame: two bits for width minus one and six for height.
   On disk 1 ($11), ACT0 uses bank 3 at $8000,
   ACT1 uses bank 2 at $A000, and ACT2-5 use banks 0-3 at $0400. Bank 2
   retains AY playback at $8000. ACT6-9 use banks 0-3 at $0400 on disk 0
   ($10); ACT10-11 use its banks 0-1 at $8000. The disks cannot be mapped simultaneously, so secondary frames
   pass through the dialogue buffer in 32-byte blocks. Staged loads stop
   before $E000, leaving the last plane visible for the 13-step loading bar.
   [compose.asm](../src/compose.asm) restores changed rectangles from bank 0
   into bank 1, redraws affected layers in order and merges overlapping
   old/new blits. Presentation does not wait for another interrupt. Stack
   reads keep the last word in BC for IRQ recovery.
5. [test.py](../src/test.py) boots the FDD through the v6emul CLI with
   Devector firmware, drives the keyboard, compares RAM banks, message
   pages and decoded AY registers, and exercises retry and replay. It also
   uses `--keystrokes` (v6emul 4feecaa) to verify the lower-right landing
   with both a held Up and a short Up press while running right with X.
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
