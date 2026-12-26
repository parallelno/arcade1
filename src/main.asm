.global main, load_scene, wait_frame, restore, blit, draw_actor
.global shot_sound, hit_sound, blast_sound, step_sound, start_message, end_message
.global caption, read_extra
.include "../../tools/v6gel/engine/common/v6_consts.asm"
.include "../../tools/v6gel/engine/common/v6_macros.asm"
.include "../../tools/v6gel/engine/controls/v6_controls_consts.asm"
.include "../../tools/v6gel/engine/os/v6_fdd_macros.asm"
.include "../../tools/v6gel/engine/sound/v6_gc_consts.asm"

BRIDGE_LEN .filesize "build/BRIDGE.BIN"
LEDGE_LEN .filesize "build/LEDGE.BIN"
ARENA_LEN .filesize "build/ARENA.BIN"
OPEN_LEN .filesize "build/OPEN.BIN"
CUBE_LEN .filesize "build/CUBE.BIN"
REPLAY_LEN .filesize "build/REPLAY.BIN"
HELLO_LEN .filesize "build/HELLO.BIN"
CONRAD_LEN .filesize "build/CONRAD.BIN"
TIME_LEN .filesize "build/TIME.BIN"
IAN_LEN .filesize "build/IAN.BIN"
WATCH_LEN .filesize "build/WATCH.BIN"
POSES_LEN .filesize "build/POSES.BIN"
ACTIONS_LEN .filesize "build/ACTIONS.BIN"
EFFECTS_LEN .filesize "build/EFFECTS.BIN"
MUSIC_LEN .filesize "build/MUSIC.BIN"
ROLL_LEN .filesize "build/ROLL.BIN"
WORLD_LEN .filesize "build/WORLD.BIN"
RUN_LEN .filesize "build/RUN.BIN"
scene_buffer = 0x8000
WORK = RAM_DISK_M_BACKBUFF | RAM_DISK_M_8F

.if MUSIC_LEN + 0x8ee0 > 0xa000 || ROLL_LEN > 0x6000 || EFFECTS_LEN > 0x7c00
    .error "music or effects exceed their RAM-disk windows"
.endif
.if ACTIONS_LEN > 0x7c00 || POSES_LEN > 0x8000 || WORLD_LEN > 0x7c00 || RUN_LEN > 0x7c00
    .error "sprite sheets exceed RAM-disk windows"
.endif

main:
            lxi sp, 0x7e00
            ; Keep the zeroed startup palette while VRAM stages the action sheet.
            mvi a, PALETTE_UPD_REQ_YES
            sta v6_palette_update_request
            hlt
            call v6_sfx_player_init
            lxi h, music_load
            call fdd_load
            jc disk_error
            lxi h, sheets
            mvi e, 3
            call fdd_load_files
            jc disk_error
            ; The lower half of bank 3 is accessible only through SP.
            lxi d, SCR_BUFF0_ADDR
            lxi h, 0x0400 + ACTIONS_LEN
            lxi b, ACTIONS_LEN
            mvi a, RAM_DISK_S3
            call mem_copy_to_ram_disk
            lxi h, effects_load
            call fdd_load
            jc disk_error
            lxi d, SCR_BUFF0_ADDR
            lxi h, 0x0400 + EFFECTS_LEN
            lxi b, EFFECTS_LEN
            mvi a, RAM_DISK_S_BACKBUFF2
            call mem_copy_to_ram_disk
            lxi h, world_load
            call fdd_load
            jc disk_error
            lxi d, SCR_BUFF0_ADDR
            lxi h, 0x0400 + WORLD_LEN
            lxi b, WORLD_LEN
            mvi a, RAM_DISK_S_BACKBUFF
            call mem_copy_to_ram_disk
            lxi h, run_load
            call fdd_load
            jc disk_error
            lxi d, SCR_BUFF0_ADDR
            lxi h, 0x0400 + RUN_LEN
            lxi b, RUN_LEN
            mvi a, RAM_DISK_S2
            call mem_copy_to_ram_disk
            jmp play

start_message:
            CALL_RAM_DISK_FUNC(v6_gc_init_song, RAM_DISK_MUSIC, true)
            CALL_RAM_DISK_FUNC(v6_gc_start, RAM_DISK_MUSIC)
            ret
end_message:
            jmp v6_gc_pause

load_scene:
            mov e, a
            mvi d, 0
            cpi 5
            jc stage_room
            cpi 11
            jc load_file
stage_room:
            ; Blank the palette while VRAM stages compressed room data.
            lxi h, v6_palette
            mvi b, 16
blackout:
            mvi m, 0
            inx h
            dcr b
            jnz blackout
            mvi a, PALETTE_UPD_REQ_YES
            sta v6_palette_update_request
            hlt
load_file:
            lxi h, scene_loads
            .loop 7
                dad d
            .endloop
            call fdd_load
            jc disk_error
            lda scene
            cpi 5
            jc decode_room
            cpi 11
            jnc decode_room
            ; Small message pages keep IRQ-driven music playing during decode.
            lxi d, dialogue_buffer
            lxi b, SCR_BUFF0_ADDR
            CALL_RAM_DISK_FUNC(dzx0, RAM_DISK_M_BACKBUFF2 | RAM_DISK_M_8F)
            jmp present_room
decode_room:
            lxi d, scene_buffer
            lxi b, SCR_BUFF0_ADDR
            ; This decoder switches the normal memory window for each literal.
            di
            mvi a, RAM_DISK_M_BACKBUFF2 | RAM_DISK_M_8F
            call dzx0_rd
            ei
present_room:
            mvi a, RAM_DISK_S_BACKBUFF2 | WORK
            call copy_room
            mvi a, RAM_DISK_S_BACKBUFF
            call copy_room
            lda scene
            cpi 11
            jnc game_palette
            cpi 5
            jnc message_palette
game_palette:
            lxi h, 0x8000 + POSES_LEN - 16
            mvi a, RAM_DISK_S3
            jmp copy_palette_request_update
message_palette:
            lxi h, greens
            lxi d, v6_palette
            lxi b, 16
            call mem_copy
            mvi a, PALETTE_UPD_REQ_YES
            sta v6_palette_update_request
            ret
greens:     .byte 0, 8, 16, 24, 32, 48, 54, 127, 0, 0, 0, 0, 0, 0, 0, 0
copy_room:
            lxi h, SCR_BUFF0_ADDR
            lxi d, SCR_BUFF0_ADDR
            lxi b, 0x8000
            jmp mem_copy_from_ram_disk

shot_sound:
            lxi h, shot_cue
            jmp v6_sfx_play
step_sound:
            lxi h, step_cue
            jmp v6_sfx_play
hit_sound:
            lxi h, hit_cue
            jmp v6_sfx_play
blast_sound:
            lxi h, blast_cue
            jmp v6_sfx_play
.include "build/sfx.asm"

wait_frame:
            hlt
            lda scene
            cpi 11
            rnc
            cpi 5
            rc
            ; Scan M after the regular v6gel input pass, then restore video I/O.
            mvi a, PORT0_OUT_IN
            out 0
            mvi a, KEY_CODE_ROW_5
            out 3
            in 2
            cma
            ani 0x20
            mov b, a
            mvi a, PORT0_OUT_OUT
            out 0
            lda border_color_idx
            out 2
            lda v6_scr_offset_y
            out 3
            lda music_key
            cmp b
            rz
            mov a, b
            sta music_key
            ora a
            jnz v6_gc_flip_pause
            ret
music_key:  .byte 0
read_extra:
            mvi a, PORT0_OUT_IN
            out 0
            mvi a, KEY_CODE_ROW_0
            out 3
            in 2
            cma
            ani 4
            mov b, a
            mvi a, KEY_CODE_ROW_5
            out 3
            in 2
            cma
            ani 2
            ora b
            mov b, a
            mvi a, PORT0_OUT_OUT
            out 0
            lda border_color_idx
            out 2
            lda v6_scr_offset_y
            out 3
            mov a, b
            ret

; Restore from the composited image when the previous prompt changes.
caption:
            push h
            lxi h, 0x80d4
erase_label:
            push h
            call blit
            pop h
            mov a, h
            adi 3
            mov h, a
            cpi 0x9e
            jc erase_label
            pop d
            mvi c, 0x82
letter:
            ldax d
            ora a
            rz
            inx d
            sui 32
            mov l, a
            mvi h, 0
            dad h
            dad h
            dad h
            push d
            lxi d, letters
            dad d
            xchg
            mov h, c
            mvi l, 241
            mvi b, 8
letter_row:
            ldax d
            mov m, a
            mov a, c
            adi 0x20
            mov h, a
            ldax d
            mov m, a
            mov a, c
            adi 0x40
            mov h, a
            mvi m, 0
            mov a, c
            adi 0x60
            mov h, a
            ldax d
            mov m, a
            mov h, c
            dcr l
            inx d
            dcr b
            jnz letter_row
            pop d
            inr c
            jmp letter
restore:
            mvi a, RAM_DISK_S_BACKBUFF2 | WORK
            jmp copy_rect
blit:
            mvi a, RAM_DISK_S_BACKBUFF

; Four-plane variant of v6gel's stack blit for 24 x 44 rectangles.
; HL = byte column and bottom scanline, A = source stack + destination bank.
copy_rect:
            di
            xchg
            lxi h, 0
            dad sp
            shld restore_stack + 1
            RAM_DISK_ON_BANK()
            xchg
            mvi d, 4
restore_plane:
            mvi e, 3
restore_column:
            ; v6gel's IRQ restores the word under SP from BC. Keep the
            ; remap atomic only through the first POP B, not the whole blit.
            di
            sphl
            ei
            .loop 22
                pop b
                mov m, c
                inr l
                mov m, b
                inr l
            .endloop
            mov a, l
            sui 44
            mov l, a
            inr h
            dcr e
            jnz restore_column
            mov a, h
            adi 29
            mov h, a
            dcr d
            jnz restore_plane
            jmp finish_blit

draw_actor:
            xchg
            lda sprite_index
            cpi 142
            jc world_sheet
            sui 142
            mvi b, 0x04
            mvi c, RAM_DISK_S2 | WORK
            jmp address
world_sheet:
            cpi 112
            jc roll_sheet
            sui 112
            mvi b, 0x04
            mvi c, RAM_DISK_S_BACKBUFF | WORK
            jmp address
roll_sheet:
            cpi 90
            jc base_sheet
            sui 90
            mvi b, 0xa0
            mvi c, RAM_DISK_S2 | WORK
            jmp address
base_sheet:
            mvi b, 0x80
            mvi c, RAM_DISK_S3 | WORK
            cpi 86
            jc regular_pose
            ; The two right-facing gap poses use spare space after each sheet.
            sui 58
            cpi 30
            jc address
            sui 2
            mvi b, 0x04
            jmp address
regular_pose:
            cpi 28
            jc address
            sui 28
            mvi b, 0x04
            cpi 28
            jc address
            sui 28
            mvi c, RAM_DISK_S_BACKBUFF2 | WORK
address:
            ; Each masked frame occupies 1056 = 1024 + 32 bytes.
            mov l, a
            mvi h, 0
            .loop 5
                dad h
            .endloop
            rlc
            rlc
            add h
            add b
            mov h, a
            di
            shld sprite_sp + 1
            lxi h, 0
            dad sp
            shld restore_stack + 1
            mov a, c
            RAM_DISK_ON_BANK()
sprite_sp:
            lxi sp, 0
            xchg
            mvi d, 4
draw_plane:
            mvi e, 3
draw_column:
            ei
            .loop 44
                pop b
                mov a, m
                ana c
                ora b
                mov m, a
                inr l
            .endloop
            mov a, l
            sui 44
            mov l, a
            inr h
            dcr e
            jnz draw_column
            mov a, h
            adi 29
            mov h, a
            dcr d
            jnz draw_plane
finish_blit:
            di
restore_stack:
            lxi sp, 0
            RAM_DISK_OFF()
            ei
            ret

disk_error:
            di
            call v6_gc_pause
            mvi a, PORT0_OUT_OUT
            out 0
            xra a
            out 2
            mvi a, 7
            out 0x0c
            hlt

music_name:   .text "MUSIC   BIN"
poses_name:   .text "POSES   BIN"
actions_name: .text "ACTIONS BIN"
effects_name: .text "EFFECTS BIN"
world_name:   .text "WORLD   BIN"
run_name:     .text "RUN     BIN"
roll_name:    .text "ROLL    BIN"
bridge_name:  .text "BRIDGE  BIN"
ledge_name:   .text "LEDGE   BIN"
arena_name:   .text "ARENA   BIN"
open_name:    .text "OPEN    BIN"
cube_name:    .text "CUBE    BIN"
replay_name:  .text "REPLAY  BIN"
hello_name:   .text "HELLO   BIN"
conrad_name:  .text "CONRAD  BIN"
time_name:    .text "TIME    BIN"
ian_name:     .text "IAN     BIN"
watch_name:   .text "WATCH   BIN"
music_load: FDD_LOAD_PARAMS(music_name, RAM_DISK_S2, _gc_song_data, MUSIC_LEN)
sheets:
            FDD_LOAD_PARAMS(roll_name, RAM_DISK_S2, 0xa000, ROLL_LEN)
            FDD_LOAD_PARAMS(poses_name, RAM_DISK_S3, 0x8000, POSES_LEN)
            FDD_LOAD_PARAMS(actions_name, RAM_DISK_OFF_CMD, SCR_BUFF0_ADDR, ACTIONS_LEN)
effects_load:
            FDD_LOAD_PARAMS(effects_name, RAM_DISK_OFF_CMD, SCR_BUFF0_ADDR, EFFECTS_LEN)
world_load:
            FDD_LOAD_PARAMS(world_name, RAM_DISK_OFF_CMD, SCR_BUFF0_ADDR, WORLD_LEN)
run_load:
            FDD_LOAD_PARAMS(run_name, RAM_DISK_OFF_CMD, SCR_BUFF0_ADDR, RUN_LEN)
scene_loads:
            FDD_LOAD_PARAMS(bridge_name, RAM_DISK_OFF_CMD, scene_buffer, BRIDGE_LEN)
            FDD_LOAD_PARAMS(ledge_name, RAM_DISK_OFF_CMD, scene_buffer, LEDGE_LEN)
            FDD_LOAD_PARAMS(arena_name, RAM_DISK_OFF_CMD, scene_buffer, ARENA_LEN)
            FDD_LOAD_PARAMS(open_name, RAM_DISK_OFF_CMD, scene_buffer, OPEN_LEN)
            FDD_LOAD_PARAMS(cube_name, RAM_DISK_OFF_CMD, scene_buffer, CUBE_LEN)
            FDD_LOAD_PARAMS(replay_name, RAM_DISK_OFF_CMD, dialogue_buffer, REPLAY_LEN)
            FDD_LOAD_PARAMS(hello_name, RAM_DISK_OFF_CMD, dialogue_buffer, HELLO_LEN)
            FDD_LOAD_PARAMS(conrad_name, RAM_DISK_OFF_CMD, dialogue_buffer, CONRAD_LEN)
            FDD_LOAD_PARAMS(time_name, RAM_DISK_OFF_CMD, dialogue_buffer, TIME_LEN)
            FDD_LOAD_PARAMS(ian_name, RAM_DISK_OFF_CMD, dialogue_buffer, IAN_LEN)
            FDD_LOAD_PARAMS(watch_name, RAM_DISK_OFF_CMD, dialogue_buffer, WATCH_LEN)
.include "build/world.asm"

.pack
dialogue_buffer: .storage 2048
.endpack
