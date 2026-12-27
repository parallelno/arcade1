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
| Walk / Run | Higher walk step ticks slow walking. Each run rate unit adds four pixels/second. Walk has eight poses; run has twelve. Each timing interval covers a pair of poses. Both clips show two-pixel half-steps. |
| Gun walk / Draw gun | Eight full-body strides carry the pistol by the shoulder. The first half of each step uses a distinct pre-shifted pose. Holstering reverses the two draw poses. |
| Crouch / Gun crouch | Five ticks of knee bend followed by the low stance. Crouch fire returns to the armed low stance. |
| Standing jump | Standing and walking use the same vertical jump. Adjust wind-up, ticks per sample, 13 vertical offsets and landing recovery. Offsets are interpolated every tick; only the last sample is zero. |
| Forward jump | X + Up from rest shares the standing wind-up, then travels 60 pixels in 30 ticks. |
| Running leap | Horizontal and vertical samples are interpolated every tick. Horizontal positions stay on the four-pixel collision grid. |
| Fall / Pull up | Fall ticks space the gravity samples. Pull times are cumulative ticks, strictly increasing from zero. The preview starts at the hang, interpolates the rise, then plants the feet at sample 6 while the body straightens. A grounded climb first plays the standing jump through its apex. |
| Opening descent / Roll | Descent samples are individual holds, not timestamps. One roll hold unit is three display ticks. Each of the five poses moves four pixels once, so longer holds do not increase distance. |
| Aim / Crouch fire / Projectiles | Shared fire delay in updates; Shot and Plasma travel in multiples of four pixels per update. |
| Stunbot: Deploy / Burst | Adjust arm vulnerability duration, patrol period and explosion duration. |
| Mutant: Rest / Attack / Death | Preview grip changes, weapon raise, firing, recoil, crouch and backward fall. Attack shares the deployment duration with Stunbot. The final prone pose stays until room exit. |

One display tick is about 20 ms. The game processes movement every tick and combat timers every three ticks, drawing the latest state when the renderer is available. The viewer compresses the opening descent vertically and does not simulate terrain, input or enemy AI. Use the emulator for actual contact and travel.

**Sprite pairs** selects native artwork, not a new drawing. An even slot and its four-pixel-shifted partner are replaced together. The build derives the extra two- and six-pixel walk/run shifts from the selected pair. Assignments apply globally to the displayed source slot, including other clips that use it. Opposite-facing records are separate, not automatically mirrored. Select the original number to clear a replacement. Generated poses (slots 210 and above) are preview-only and do not appear in the replacement list.

For example, select **Runner > Walk**, change **Walk step ticks** from 8 to 16, save and rebuild. Walking should slow down; sprinting should not. Restore 8 and rebuild before checking the reference route. Settings live in [animation.json](../src/animation.json).