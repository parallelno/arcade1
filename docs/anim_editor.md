# Animation editor

From the project root run `.\make.cmd anim-editor`. With assets already built, `.\.venv\env\Scripts\python.exe -B scripts\anim_editor.py` also works. See [setup and saving](README.md#editing-workflow).

## Preview a clip

1. Choose **Runner**, **Stunbot**, **Mutant**, **Projectiles** or **World**, then choose a clip. World entries include static icons.
2. Click **Play** or press **Space** to loop. Pause and drag the timeline, or use **-1 / +1** to stop and step a tick. The readout shows time, source and mapped slot, and preview offset.
3. Choose **0.25x**, **0.5x**, **1x** or **2x** for inspection. This changes playback in Qt only. Change the right-hand game settings to alter the disk.
4. Toggle **Bounds**. Cyan is the fixed 24 by 44 graphics record. The dashed square illustrates the shared contact tolerance around the sprite's bottom-left anchor, not a per-frame hitbox. Contact radius affects enemy and projectile proximity tests, not floors or quest activation.

## Tune the game

| Selection | Inspector settings |
| --- | --- |
| Walk / Run | Higher walk step ticks slow walking. Each run rate unit adds four pixels/second. Run ticks per pose controls the six-frame cycle independently of travel. Both clips show two-pixel half-steps. |
| Standing / Moving jump | Shared ticks per sample and 13 vertical offsets in pixels, interpolated every tick. Only the last sample is zero. Standing adds wind-up and landing recovery; moving adds a four-pixel-aligned travel limit. |
| Running leap | Horizontal and vertical samples are interpolated every tick. Horizontal positions stay on the four-pixel collision grid. |
| Fall / Pull up | Fall ticks space the gravity samples. Pull times are cumulative ticks, strictly increasing from zero. |
| Opening descent / Roll | Descent samples are individual holds, not timestamps. One roll hold unit is three display ticks. Each of the five poses moves four pixels once, so longer holds do not increase distance. |
| Aim / Crouch fire / Projectiles | Shared fire delay in updates; Shot and Plasma travel in multiples of four pixels per update. |
| Deploy / Patrol / Burst | Adjust arm vulnerability duration, patrol period and explosion duration. Shared controls affect every user of that setting. |

One display tick is about 20 ms. The game processes movement every tick and combat timers every three ticks, drawing the latest state when the renderer is available. The viewer compresses the opening descent vertically and does not simulate terrain, input or enemy AI. Use the emulator for actual contact and travel.

**Sprite pairs** selects native artwork, not a new drawing. An even slot and its four-pixel-shifted partner are replaced together. The build derives the extra two- and six-pixel walk/run shifts from the selected pair. Assignments apply globally to the displayed source slot, including other clips that use it. Opposite-facing records are separate, not automatically mirrored. Select the original number to clear a replacement.

For example, select **Runner > Walk**, change **Walk step ticks** from 8 to 16, save and rebuild. Walking should slow down; sprinting should not. Restore 8 and rebuild before checking the reference route. Settings live in [animation.json](../src/animation.json).