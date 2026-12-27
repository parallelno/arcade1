.global main, load_scene, wait_frame, compose, sprite_bottom, old_frames
.global shot_sound, hit_sound, blast_sound, start_message, end_message
.global caption
.include "common/v6_consts.asm"
.include "common/v6_macros.asm"
.include "controls/v6_controls_consts.asm"
.include "os/v6_fdd_macros.asm"
.include "sound/v6_gc_consts.asm"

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
MUSIC_LEN .filesize "build/MUSIC.BIN"
ACT0_LEN .filesize "build/ACT0.BIN"
ACT1_LEN .filesize "build/ACT1.BIN"
ACT2_LEN .filesize "build/ACT2.BIN"
ACT3_LEN .filesize "build/ACT3.BIN"
ACT4_LEN .filesize "build/ACT4.BIN"
ACT5_LEN .filesize "build/ACT5.BIN"
ACT6_LEN .filesize "build/ACT6.BIN"
ACT7_LEN .filesize "build/ACT7.BIN"
ACT8_LEN .filesize "build/ACT8.BIN"
ACT9_LEN .filesize "build/ACT9.BIN"
ACT10_LEN .filesize "build/ACT10.BIN"
ACT11_LEN .filesize "build/ACT11.BIN"
scene_buffer = 0x8000
WORK = RAM_DISK_M_BACKBUFF | RAM_DISK_M_8F

.if MUSIC_LEN + 0x8ee0 > 0xa000
    .error "music exceeds its RAM-disk window"
.endif

main:
            lxi sp, 0x7e00
            ; Only plane 0 is visible while the other three stage sprite files.
            lxi h, 0xe000
            xra a
clear_bar:
            mov m, a
            inx h
            cmp h
            jnz clear_bar
            lxi h, v6_palette
            mvi b, 8
bar_palette:
            mvi m, 0
            inx h
            mvi m, 255
            inx h
            dcr b
            jnz bar_palette
            mvi h, 0xe3
            mvi b, 26
bar_outline:
            mvi l, 123
            mvi m, 255
            mvi l, 132
            mvi m, 255
            inr h
            dcr b
            jnz bar_outline
            mvi h, 0xe2
            mvi a, 1
            call bar_column
            mvi h, 0xfd
            mvi a, 128
            call bar_column
            mvi a, PALETTE_UPD_REQ_YES
            sta v6_palette_update_request
            hlt
            call v6_sfx_player_init
            lxi h, sheets
            mvi d, 0xe3
load_resource:
            push d
            push h
            call fdd_load
            jc disk_error
            pop h
            lxi b, 7
            dad b
            mov a, m
            inx h
            ora a
            jz resource_done
            ; Lower half-banks are accessible only through SP.
            mov c, m
            inx h
            mov b, m
            inx h
            push h
            lxi h, 0x0400
            cpi 192
            jc resource_base
            lxi h, 0x8000
resource_base:
            dad b
            lxi d, SCR_BUFF0_ADDR
            ora a
            jm store_extra
            call mem_copy_to_ram_disk
            jmp stored
store_extra:
            ; The engine's IRQ restores only disk 1. Load disk 0 with
            ; interrupts masked before music or gameplay has started.
            ani 63
            shld extra_end + 1
            lxi h, 0
            dad sp
            shld extra_restore + 1
            mov h, b
            mov l, c
            dad d
            di
            out RAM_DISK0_PORT
extra_end:
            lxi sp, 0
store_word:
            dcx h
            mov b, m
            dcx h
            mov c, m
            push b
            mov a, l
            ora a
            jnz store_word
            mov a, h
            cpi 0x80
            jnz store_word
            xra a
            out RAM_DISK0_PORT
extra_restore:
            lxi sp, 0
            ei
stored:
            pop h
resource_done:
            pop d
            push h
            mov h, d
            mvi a, 255
            call bar_column
            call bar_column
            mov d, h
            pop h
            mov a, d
            cpi 0xfd
            jnz load_resource
            lxi h, sample_controls
            shld controls_check_func_ptr
            jmp play
bar_column:
            mvi l, 123
            .loop 10
                mov m, a
                inr l
            .endloop
            inr h
            ret

; The engine increments its IRQ clock immediately after this hook.
sample_controls:
            call controls_keys_check
            ; Row 7 has Z (bit 2) and X (bit 0). Ignore PS/Alt and Tab.
            mvi a, PORT0_OUT_IN
            out 0
            mvi a, KEY_CODE_ROW_7
            out 3
            in 2
            cma
            mov c, a
            ani 4
            rrc
            rrc
            rrc
            mov b, a
            mov a, c
            ani 1
            rrc
            rrc
            ora b
            mov b, a
            mvi a, KEY_CODE_ROW_5
            out 3
            in 2
            cma
            ani 2
            rlc
            rlc
            rlc
            ora b
            mov b, a
            mvi a, PORT0_OUT_OUT
            out 0
            lda v6_action_code
            ani 0x2f
            ora b
            sta v6_action_code
            lda game_updates_required
            mov e, a
            mvi d, 0
            lxi h, input_history
            dad d
            lda v6_action_code
            mov m, a
            ret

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
            cpi 4
            jz decode_pickup
            cpi 5
            jc decode_room
            cpi 11
            jnc decode_room
            ; Small message pages keep IRQ-driven music playing during decode.
            lxi d, dialogue_buffer
            lxi b, SCR_BUFF0_ADDR
            call dzx0
            jmp message_palette
decode_pickup:
            lxi h, 0x10000 - CUBE_LEN
            lxi d, dialogue_buffer
            lxi b, 1024
            call mem_copy
            lxi d, 0x10000 - CUBE_LEN + 1024
            lxi b, SCR_BUFF0_ADDR
            call dzx0
            lxi h, dialogue_buffer
            lxi d, 0xfc00
            lxi b, 1024
            call mem_copy
            jmp game_palette
decode_room:
            lxi d, scene_buffer
            lxi b, SCR_BUFF0_ADDR
            ; This decoder switches the normal memory window for each literal.
            di
            mvi a, RAM_DISK_M_BACKBUFF2 | RAM_DISK_M_8F
            call dzx0_rd
            ei
            mvi a, RAM_DISK_S_BACKBUFF2 | WORK
            call copy_room
            mvi a, RAM_DISK_S_BACKBUFF
            call copy_room
game_palette:
            lxi h, game_colors
            jmp set_colors
message_palette:
            lxi h, greens
set_colors:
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

; Restore from the composited image when the previous prompt changes.
caption:
            push h
            lxi h, 0x1e08
            call set_size
            lxi h, 0x80ea
            call blit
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
.include "src/compose.asm"
.include "build/sprites.asm"
restore:
            mvi a, RAM_DISK_S_BACKBUFF2 | WORK
            jmp copy_rect
blit:
            mvi a, RAM_DISK_S_BACKBUFF

; HL = byte column and bottom scanline, A = source stack + destination bank.
copy_rect:
            xchg
            sta copy_bank + 1
            ; Five instructions per pair, up to two overlapping 44-row poses.
            lda rows
            sta row_reset + 1
            rrc
            mov b, a
            add a
            add a
            add b
            cma
            inr a
            mov c, a
            mvi b, 255
            lxi h, copy_end + 5
            dad b
            shld copy_tail + 1
            lda columns
            sta restore_plane + 1
            mov b, a
            mvi a, 32
            sub b
            sta plane_step + 1
            lxi h, 0
            dad sp
            shld restore_stack + 1
copy_bank:
            mvi a, 0
            di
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
            pop b
            mov m, c
            inr l
            mov m, b
            inr l
copy_tail:
            jmp 0
            .loop 43
                pop b
                mov m, c
                inr l
                mov m, b
                inr l
            .endloop
copy_end:
            mov a, l
row_reset:
            sui 0
            mov l, a
            inr h
            dcr e
            jnz restore_column
            mov a, h
plane_step:
            adi 0
            mov h, a
            dcr d
            jnz restore_plane
            jmp finish_blit

; HL = packed frame, DE = destination. BC must remain the last POP word.
draw_actor:
            dad h
            dad h
            lxi b, sprite_table
            dad b
            mov a, m
            sta sprite_sp + 1
            inx h
            mov a, m
            sta sprite_sp + 2
            inx h
            mov c, m
            inx h
            mov a, m
            rlc
            rlc
            ani 3
            inr a
            sta draw_plane + 1
            mov b, a
            mvi a, 32
            sub b
            sta draw_step + 1
            mov a, c
            ani RAM_DISK_M_8F
            jnz frame_ready
            push d
            call fetch_frame
            pop d
            mvi c, WORK
frame_ready:
            mov a, e
            sta draw_bottom + 1
            lxi h, 0
            dad sp
            shld restore_stack + 1
            mov a, c
            di
            RAM_DISK_ON_BANK()
sprite_sp:
            lxi sp, 0
            xchg
            mvi d, 4
draw_plane:
            mvi e, 3
draw_column:
            ; Header: bottom offset (bit 7 selects opaque) and unrolled entry.
            ei
            pop b
draw_bottom:
            mvi a, 0
            add c
            mov l, a
            mov a, c
            ora a
            jm opaque_column
            mov a, b
            adi <draw_rows
            sta draw_tail + 1
            mvi a, 0
            aci >draw_rows
            sta draw_tail + 2
draw_tail:
            jmp 0
draw_rows:
            .loop 44
                pop b
                mov a, m
                ana c
                ora b
                mov m, a
                inr l
            .endloop
column_done:
            inr h
            dcr e
            jnz draw_column
            mov a, h
draw_step:
            adi 0
            mov h, a
            dcr d
            jnz draw_plane
            jmp finish_blit
opaque_column:
            mov a, l
            xri 128
            mov l, a
            mov a, b
            adi <opaque_rows
            sta opaque_tail + 1
            mvi a, 0
            aci >opaque_rows
            sta opaque_tail + 2
opaque_tail:
            jmp 0
opaque_rows:
            .loop 44
                pop b
                mov m, b
                inr l
            .endloop
            jmp column_done
finish_blit:
            di
restore_stack:
            lxi sp, 0
            RAM_DISK_OFF()
            ei
            ret

; Disk 0 cannot be mapped alongside the disk 1 working image. Stage one
; frame in the inactive dialogue buffer, allowing IRQs between 32-byte reads.
fetch_frame:
            mov a, c
            sta fetch_bank + 1
            lxi h, 0
            dad sp
            shld fetch_restore + 1
            lhld sprite_sp + 1
            di
            out RAM_DISK0_PORT
            sphl
            pop b
            mov a, c
            sta fetch_count + 1
            lxi h, dialogue_buffer
            shld sprite_sp + 1
            jmp fetch_block
fetch_more:
            di
fetch_bank:
            mvi a, 0
            out RAM_DISK0_PORT
            xchg
            sphl
            xchg
fetch_block:
            .loop 16
                pop b
                mov m, c
                inx h
                mov m, b
                inx h
            .endloop
            xchg
            lxi h, 0
            dad sp
            xchg
            xra a
            out RAM_DISK0_PORT
fetch_restore:
            lxi sp, 0
            ei
fetch_count:
            mvi a, 0
            dcr a
            sta fetch_count + 1
            jnz fetch_more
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
act0_name:    .text "ACT0    BIN"
act1_name:    .text "ACT1    BIN"
act2_name:    .text "ACT2    BIN"
act3_name:    .text "ACT3    BIN"
act4_name:    .text "ACT4    BIN"
act5_name:    .text "ACT5    BIN"
act6_name:    .text "ACT6    BIN"
act7_name:    .text "ACT7    BIN"
act8_name:    .text "ACT8    BIN"
act9_name:    .text "ACT9    BIN"
act10_name:   .text "ACT10   BIN"
act11_name:   .text "ACT11   BIN"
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
sheets:
            FDD_LOAD_PARAMS(music_name, RAM_DISK_S2, _gc_song_data, MUSIC_LEN)
            .byte 0
            FDD_LOAD_PARAMS(act0_name, RAM_DISK_S3, 0x8000, ACT0_LEN)
            .byte 0
            FDD_LOAD_PARAMS(act1_name, RAM_DISK_S2, 0xa000, ACT1_LEN)
            .byte 0
            FDD_LOAD_PARAMS(act2_name, RAM_DISK_OFF_CMD, SCR_BUFF0_ADDR, ACT2_LEN)
            .byte RAM_DISK_S0
            .word ACT2_LEN
            FDD_LOAD_PARAMS(act3_name, RAM_DISK_OFF_CMD, SCR_BUFF0_ADDR, ACT3_LEN)
            .byte RAM_DISK_S1
            .word ACT3_LEN
            FDD_LOAD_PARAMS(act4_name, RAM_DISK_OFF_CMD, SCR_BUFF0_ADDR, ACT4_LEN)
            .byte RAM_DISK_S2
            .word ACT4_LEN
            FDD_LOAD_PARAMS(act5_name, RAM_DISK_OFF_CMD, SCR_BUFF0_ADDR, ACT5_LEN)
            .byte RAM_DISK_S3
            .word ACT5_LEN
            FDD_LOAD_PARAMS(act6_name, RAM_DISK_OFF_CMD, SCR_BUFF0_ADDR, ACT6_LEN)
            .byte 128 | RAM_DISK_S0
            .word ACT6_LEN
            FDD_LOAD_PARAMS(act7_name, RAM_DISK_OFF_CMD, SCR_BUFF0_ADDR, ACT7_LEN)
            .byte 128 | RAM_DISK_S1
            .word ACT7_LEN
            FDD_LOAD_PARAMS(act8_name, RAM_DISK_OFF_CMD, SCR_BUFF0_ADDR, ACT8_LEN)
            .byte 128 | RAM_DISK_S2
            .word ACT8_LEN
            FDD_LOAD_PARAMS(act9_name, RAM_DISK_OFF_CMD, SCR_BUFF0_ADDR, ACT9_LEN)
            .byte 128 | RAM_DISK_S3
            .word ACT9_LEN
            ; Bit 7 selects disk 0, bit 6 selects its upper half-bank.
            FDD_LOAD_PARAMS(act10_name, RAM_DISK_OFF_CMD, SCR_BUFF0_ADDR, ACT10_LEN)
            .byte 192 | RAM_DISK_S0
            .word ACT10_LEN
            FDD_LOAD_PARAMS(act11_name, RAM_DISK_OFF_CMD, SCR_BUFF0_ADDR, ACT11_LEN)
            .byte 192 | RAM_DISK_S1
            .word ACT11_LEN
scene_loads:
            FDD_LOAD_PARAMS(bridge_name, RAM_DISK_OFF_CMD, scene_buffer, BRIDGE_LEN)
            FDD_LOAD_PARAMS(ledge_name, RAM_DISK_OFF_CMD, scene_buffer, LEDGE_LEN)
            FDD_LOAD_PARAMS(arena_name, RAM_DISK_OFF_CMD, scene_buffer, ARENA_LEN)
            FDD_LOAD_PARAMS(open_name, RAM_DISK_OFF_CMD, scene_buffer, OPEN_LEN)
            FDD_LOAD_PARAMS(cube_name, RAM_DISK_OFF_CMD, 0x10000 - CUBE_LEN, CUBE_LEN)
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
