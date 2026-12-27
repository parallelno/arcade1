# Screen editor

Run `.\make.cmd screen-editor` from the project root, or `.\.venv\env\Scripts\python.exe -B scripts\screen_editor.py` after building assets. See [setup and saving](README.md#editing-workflow). The editor writes [screens.json](../src/screens.json), not the background images.

## Navigate and place elements

Choose a screen at the top. The 26 rooms have 28 configurations: B1 has opening and return versions, B2 has Holocube and lift versions. C1 is the combat arena. The editor starts on D1.

Both B1 views share the same floors. Edit **Upper shelf** and **Lower shelf** in the opening view to set the two right-hand landings. Both lead into C1 and support the return trip at the same height, with or without the Holocube.

In B2's Holocube view, **Pit left** and **Pit right** bound the small upper platform beneath the B1 gap. It must cover every position where the runner can fall through. In C1, the low floor's right edge sets the pillar collision limit on both lower levels. The middle floor's left edge sets the wall at the end of the bridge.

In B2's Holocube view, the middle platform endpoints are solid walls. The separate lift view keeps its left exit to A2.

Toggle **Grid** for 16-pixel squares. The pointer shows native coordinates: X increases to the right; Y is height above the bottom of the 256 by 256 screen. Positions refer to the sprite's bottom-left anchor. X ranges from 0 to 232 in steps of four. Standard floor heights are 10, 92 and 174; early scenes also use 91 or 93.

Select an entry in the list or click its small anchor on the map. The selection turns white. Drag horizontally to snap X to four pixels, or edit the inspector. Use the list for overlapping or hidden handles. Layer checkboxes hide overlays without deleting data.

| Layer | Editing behavior |
| --- | --- |
| Green: Platform | Drag either endpoint of an inclusive walkable span. Use Enabled where available to add or remove a floor. The endpoints describe actor positions, not the artwork's pixel edges. |
| Blue: Exit | Select the left or right link, destination and required departure height. `0` closes it. A return link must be set separately. |
| Red: Enemy | Add up to two enemies per regular room. Choose Stunbot or Mutant, X (8 to 224) and level. The short line shows Stunbot patrol extent. Mutants hold their position and face the player. |
| Yellow: Quest | Add a point, choose its level and action, then set an icon and label. Icon `0` is an invisible trigger. The line shows the 20-pixel activation range on either side. |
| Purple: Object | Adjust existing scene-specific anchors such as starts, grabs, barriers, mines, mist and sentries. These are not arbitrary new triggers. |

**Remove** deletes the selected enemy or quest. The introductory scenes use fixed object slots instead. Reopen the screen editor after changing animation mappings to refresh sprite previews.

## Check collision changes

In D1, select **Platform High** to edit the left branch, then **Object Right shelf** to move the other lip. Leave a gap and room for the hanging sprite. Test walking left into C1, walking off the lip, Down to hang, Up to return and dropping to the middle branch. In C5, edit **Pit left** and **Pit right** rather than the middle span.

Saving checks the floor on both sides of each horizontal link, including the upper E3/F3 crossing. A right exit needs support at X 232 and at X 8 in the destination; a left exit needs X 0 and X 224 respectively. The D1 return to C1 uses X 220 on the high shelf. If validation names a missing floor, adjust that room's span or change the link before saving.

## Quest rules

Labels accept 1 to 28 uppercase letters, digits or spaces. The action, not the label or icon, determines behavior. For example, `GENERATOR` recharges, `SAVE` records progress and `LIFT_UP` raises the player. Vertical exits use room-specific destinations. Do not place upward lifts at the top or downward lifts at the bottom.

Inventory flags are shared: collecting a stone can hide other stone points. Some points depend on earlier actions, such as rescuing the injured character before the ID card appears. If several active points overlap, the last matching one wins. C3 reserves its icon slots for the bridge; F3, B3, C4, B5 and D4 allow one quest icon each; other regular rooms allow two.

The map shows configured elements together, not live quest state. [Stage logic](../src/stage.h) still defines prerequisites, conditional barriers, special transfers and checkpoint restoration. Validation checks data limits, not reachability. Save, rebuild and test both directions of changed routes using the [walkthrough](../design/plan.md#beyond-c1).
