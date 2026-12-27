// Titan Jungle. Coordinates are the bottom left of the actor, in Vector pixels.
enum { LOW = 10, MID = 92, HIGH = 174 };
enum { STONE = 1, DOOR, CARTRIDGE, CHARGED, BRIDGE_ON, LIFT_ON, TELEPORTER,
       RESCUED, ID_CARD, SWITCH, HUNDRED, KEY, FIFTY, FIVE_HUNDRED, UNLOCKED,
       BELT, SENSOR, EAST_LIFT, FLAGS };
static u8 flag[FLAGS], last_extra, item_index, lift_y, mine_time;
static u8 drop_limit;
static u8 saved[FLAGS], saved_enemies[ROOM_COUNT];
u8 checkpoint;
static const char *label, *shown;
static u8 label_time;
static void damage(void);
static void find_points(void);

typedef struct {
    u8 left, right, left_y, right_y;
    // Inclusive spans for low, middle and high platforms. 255 means absent.
    u8 lo, end_lo, mid, end_mid, high, end_high;
} Room;

#include "build/rooms.inc"
static const Room *room;

// Each encounter is retained independently on the return trip.
typedef struct { u8 room_id, slot, x, y, human; } Enemy;
#include "build/encounters.inc"

static void stage_start(void) {
    room = &rooms[scene - A1];
    runner_x = entry_x;
    height = entry_y;
    facing = runner_x > 128 ? 2 : 0;
    armor[0] = armor[1] = 0;
    for (const Enemy *e = encounters; e < encounters + sizeof encounters / sizeof *e; ++e) {
        if (e->room_id != scene) continue;
        u8 i = e->slot;
        if (defeated[scene] & (i + 1)) continue;
        mutant[i] = e->human;
        armor[i] = e->human + 1;
        anchor[i] = drone_x[i] = e->x;
        enemy_y[i] = e->y;
    }
    shown = label = 0;
    find_points();
    label_time = lift_y = mine_time = drop_limit = 0;
}

static void travel(u8 next, u8 x, u8 y) {
    entry_x = x;
    entry_y = y;
    enter(next);
}

static void cross_edge(u8 next, u8 x) {
    entry_roll = rolling;
    travel(next, x, height);
}

static void restart_stage(void) {
    health = 4;
    if (!checkpoint) {
        enter(scene);
        return;
    }
    for (u8 i = 0; i < FLAGS; ++i) flag[i] = saved[i];
    for (u8 i = 0; i < ROOM_COUNT; ++i) defeated[i] = saved_enemies[i];
    travel(A3, 32, LOW);
}

enum { SAVE = FLAGS, GENERATOR, DOWN_EXIT, UP_EXIT, LIFT_UP, LIFT_DOWN };
typedef struct { u8 id, x, y, action, icon; const char *name; } Point;
#include "build/points.inc"
static const Point *active;
static const Point *first_point, *end_point;

static void find_points(void) {
    const Point *end = points + sizeof points / sizeof *points;
    first_point = points;
    while (first_point != end && first_point->id != scene) ++first_point;
    end_point = first_point;
    while (end_point != end && end_point->id == scene) ++end_point;
}

static u8 distance(u8 x) {
    return x > runner_x ? x - runner_x : runner_x - x;
}

static void draw_stage(void) {
    // v6clang clobbers a register-held iterator when storing active.
    static const Point *volatile p;
    u8 slot = ITEM;
    active = 0;
    for (p = first_point; p != end_point; ++p) {
        if (p->action < FLAGS && flag[p->action]) continue;
        if (p->action == ID_CARD && !flag[RESCUED]) continue;
        if (p->action == TELEPORTER && (!flag[LIFT_ON] || flag[RESCUED])) continue;
        if (p->action == CARTRIDGE && flag[BRIDGE_ON]) continue;
        if (p->icon) place(slot++, p->x, p->y, p->icon);
        if (p->y == height && distance(p->x) <= 20) active = p;
    }
    if (lift_y) place(EXTRA, runner_x, lift_y - 10, LIFT);
    if (scene == C3 && flag[BRIDGE_ON]) {
        for (u8 x = 48; x < 168; x += 20) place(slot++, x, MID - 4, BEAM);
    }
    if (scene == F3) place(PROP, F3_MINE, LOW, MINE);
    if (scene == B3) place(PROP, B3_MINE, LOW, MINE);
    if (scene == C4 && !flag[SWITCH]) place(PROP, C4_MIST, MID, MINE);
    if (scene == E4) place(EXTRA, E4_SENTRY, flag[FIVE_HUNDRED] ? 56 : HIGH - 32, GUN);
    if (scene == A5) place(EXTRA, A5_SENTRY, MID - 32, GUN);
    if (scene == B5) place(PROP, B5_ACID, LOW, ACID);
    if (scene == D4) place(PROP, D4_ACID, LOW, ACID);
}

static void notice(const char *s) {
    label = s;
    label_time = 20;
}

static void prompt(void) {
    const char *s = 0;
    if (label_time) {
        s = label;
    } else if (active) s = active->name;
    if (shown != s) {
        shown = s;
        caption(s ? s : "");
    }
}

static const char *const inventory[] = {
    "SHIELD", "STONE", 0, "MAGNETIC CARTRIDGE", "CHARGED CARTRIDGE", 0,
    0, "TELEPORTER", 0, "ID CARD", 0, "CREDITS 100", "KEY", "CREDITS 50",
    "CREDITS 500", 0, "ANTI GRAVITY BELT", 0, 0
};
static void inspect_item(void) {
    while (++item_index < FLAGS) {
        if (flag[item_index] && inventory[item_index]) {
            notice(inventory[item_index]);
            return;
        }
    }
    item_index = 0;
    static const char *const shields[] = {"SHIELD 0","SHIELD 1","SHIELD 2","SHIELD 3","SHIELD 4"};
    notice(shields[health]);
}

static void ride(u8 destination) {
    while (height != destination) {
        height += height < destination ? 2 : -2;
        lift_y = height;
        render();
    }
    lift_y = 0;
    render();
    reset_clock = 1;
}

static void finish_stage(void) {
    for (u8 i = 0; i < FLAGS; ++i) flag[i] = 0;
    for (u8 i = 0; i < ROOM_COUNT; ++i) defeated[i] = 0;
    checkpoint = viewed = item_index = armed = crouched = 0;
    enter(OPENING);
}

static void use_point(void) {
    u8 a = active->action;
    if (a == SAVE) {
        for (u8 i = 0; i < FLAGS; ++i) saved[i] = flag[i];
        for (u8 i = 0; i < ROOM_COUNT; ++i) saved_enemies[i] = defeated[i];
        checkpoint = 1;
        notice("SAVE");
    } else if (a == GENERATOR) {
        health = 4;
        if (flag[CARTRIDGE] && !flag[BRIDGE_ON]) {
            flag[CHARGED] = 1;
            notice("CHARGED CARTRIDGE");
        } else notice("SHIELD 4");
    } else if (a == DOWN_EXIT) {
        if (scene == D1) travel(D2, 60, HIGH);
        else if (scene == D2) {
            if (flag[CARTRIDGE]) travel(D3, 128, HIGH);
            else notice("MAGNETIC CARTRIDGE");
        } else if (scene == A1) travel(A2, 40, HIGH);
        else if (scene == A2) travel(A3, 124, MID);
        else if (scene == E2) travel(E3, 148, HIGH);
        else if (scene == B3) {
            if (flag[ID_CARD]) travel(B4, 40, HIGH);
            else notice("ID CARD");
        }
        else if (scene == A4 && height == MID) {
            if (flag[ID_CARD]) ride(LOW);
            else notice("ID CARD");
        } else if (scene == A4) travel(A5, 80, HIGH);
    } else if (a == UP_EXIT) {
        if (scene == A2) travel(A1, 40, LOW);
        else if (scene == A3) travel(A2, 128, LOW);
        else if (scene == E3) travel(E2, 128, LOW);
        else if (scene == B4) travel(B3, 36, LOW);
    } else if (a == LIFT_UP) {
        if (scene == B3) travel(B2, 96, LOW);
        else if (scene == E2 && !flag[EAST_LIFT]) notice("SENSOR");
        else ride(height + 82);
    } else if (a == LIFT_DOWN) {
        if (scene == B2) travel(B3, 96, LOW);
        else ride(LOW);
    } else {
        if ((a == DOOR || a == LIFT_ON || a == SENSOR) && !flag[STONE]) {
            notice("STONE");
            return;
        }
        if (a == BRIDGE_ON && !flag[CHARGED]) { notice("ENERGY GENERATOR"); return; }
        if (a == RESCUED && !flag[TELEPORTER]) { notice("TELEPORTER"); return; }
        if (a == UNLOCKED && !flag[KEY]) {
            if (!flag[ID_CARD]) { notice("KEY"); return; }
            notice("ID CARD");
            flag[UNLOCKED] = 1;
            return;
        }
        if (a == BELT && !(flag[HUNDRED] && flag[FIFTY] && flag[FIVE_HUNDRED])) {
            notice("CREDITS");
            return;
        }
        flag[a] = 1;
        notice(active->name);
        if (a == BRIDGE_ON) flag[CHARGED] = flag[CARTRIDGE] = 0;
        if (a == RESCUED) flag[TELEPORTER] = 0;
        if (a == SENSOR) {
            defeated[A5] = 3;
            armor[0] = armor[1] = 0;
            blast[0] = blast[1] = BLAST_TICKS;
            blast_sound();
        }
        if (a == BELT) {
            flag[HUNDRED] = flag[FIFTY] = flag[FIVE_HUNDRED] = 0;
            notice("ANTI GRAVITY BELT");
        }
    }
}

static u8 interact(void) {
    if (!grounded) return 0;
    if (!armed && !used_action && keys == RUN && walking != 2 && active) {
        used_action = 1;
        use_point();
        return 1;
    }
    if (armed || keys != DOWN || height == LOW) return 0;
    if (scene == A4 && (height == MID || !flag[UNLOCKED])) return 0;
    if (scene == D2 && !flag[DOOR]) return 0;
    u8 left = height == HIGH ? room->high : room->mid;
    u8 right = height == HIGH ? room->end_high : room->end_mid;
    if (scene == D1 && runner_x >= D1_RIGHT_SHELF && height == HIGH) {
        left = D1_RIGHT_SHELF;
        right = 232;
    }
    if (right <= 220 && distance(right) <= 8) grab(right, height, 2);
    else if (left >= 8 && distance(left) <= 8 && !(scene == D1 && height == MID))
        grab(left, height, 0);
    else return 0;
    return 1;
}

static u8 railing_room(void) {
    return scene == OPENING || scene == LEDGE;
}

static void catch_ledge(void) {
    // Only catch the facing lip within reach at the top of a running leap.
    u8 lip;
    if (railing_room() && jump_base == LOW && !facing) lip = LEDGE_GRAB;
    else if (scene == ARENA && facing) lip = jump_base == LOW ? 104 : 40;
    else if (scene >= A1) {
        if (scene == E2 && !flag[EAST_LIFT]) return;
        if (scene == A4 && jump_base == LOW) return;
        if (jump_base == LOW) lip = facing ? room->end_mid : room->mid;
        else if (scene == D1 && !facing) lip = D1_RIGHT_SHELF;
        else lip = facing ? room->end_high : room->high;
    } else return;
    if (lip < 8 || lip > 220) return;
    if (distance(facing ? lip + 12 : lip - 8) <= 8)
        grab(lip, railing_room() ? 93 : jump_base + 82, facing);
}

static void stage_climb(void) {
    u8 start = room->mid, end = room->end_mid;
    if (keys & RIGHT || height == HIGH) return;
    if (height == MID) {
        if (scene == D1) {
            if (runner_x <= D1_HIGH_R + 28) jump_to(D1_HIGH_R, HIGH, 2);
            else if (runner_x + 24 >= D1_RIGHT_SHELF) jump_to(D1_RIGHT_SHELF, HIGH, 0);
            return;
        }
        start = room->high;
        end = room->end_high;
    }
    if (start == 255 || runner_x + 48 < start || runner_x > end + 48) return;
    if (scene == E2 && !flag[EAST_LIFT]) return;
    if (scene == A4 && height == LOW) return;
    u8 x = runner_x;
    if (x < start) x = start;
    if (x > end) x = end;
    if (x < 8) x = 8;
    jump_to(x, height + 82, 0);
}

static void barriers(void) {
    // Doors and beams apply in the air too, including horizontal jumps.
    if (scene == C3 && !flag[BRIDGE_ON] && runner_x < C3_BARRIER) runner_x = C3_BARRIER;
    if (scene == D1) {
        // Walking off a lip is a short vertical drop, not a running jump.
        if (velocity == -1 && height == HIGH && runner_x > D1_HIGH_R && runner_x <= D1_HIGH_R + 8)
            drop_limit = D1_HIGH_R + 12;
        if (velocity == -1 && height == MID && runner_x > D1_MID_R && runner_x <= D1_MID_R + 8)
            drop_limit = D1_MID_R + 12;
        if (drop_limit && runner_x > drop_limit) runner_x = drop_limit;
        if (height < HIGH && old_height > LOW && runner_x < D1_MID_L) runner_x = D1_MID_L;
    }
    if (scene == D2 && !flag[DOOR]) {
        if (runner_x > D2_BARRIER) runner_x = D2_BARRIER;
        if (height < HIGH) height = HIGH;
    }
    if (scene != A4) return;
    if (!flag[UNLOCKED] && runner_x < A4_BARRIER) runner_x = A4_BARRIER;
    if (old_height >= MID && height <= MID) {
        if (runner_x < 20) runner_x = 20;
        if (runner_x > 184) runner_x = 184;
    }
}

static u8 stage_floor(void) {
    barriers();
    if (scene == D1 && runner_x >= D1_RIGHT_SHELF) land(HIGH);
    else if (runner_x >= room->high && runner_x <= room->end_high) land(HIGH);
    if (scene == C5) {
        if (runner_x <= C5_PIT_LEFT || runner_x >= C5_PIT_RIGHT) land(MID);
    } else if (runner_x >= room->mid && runner_x <= room->end_mid) land(MID);
    if (runner_x >= room->lo && runner_x <= room->end_lo) land(LOW);
    if (!grounded) {
        mine_time = 0;
        return 0;
    }
    drop_limit = 0;
    if (scene == C4 && !flag[SWITCH] && runner_x + 8 >= C4_MIST) {
        runner_x = C4_MIST - 12;
        damage();
    }
    if (height == LOW) {
        if ((scene == B3 && distance(B3_MINE) < 8) || (scene == F3 && distance(F3_MINE) < 8)) {
            if (!combat_phase && ++mine_time == 10) death = 14;
        } else mine_time = 0;
        if ((scene == B5 && distance(B5_ACID) < 10) || (scene == D4 && distance(D4_ACID) < 10))
            damage();
        if (scene == E4 && flag[FIVE_HUNDRED] && distance(E4_SENTRY) < 72 && !plasma_y) {
            plasma_x = E4_SENTRY;
            plasma_y = LOW + 10;
            plasma_left = runner_x < E4_SENTRY;
            shot_sound();
        }
    }
    if (height == HIGH && (scene == E3 || scene == F3)) {
        if (scene == E3 && runner_x == 232 && (keys & RIGHT)) {
            cross_edge(F3, 8);
            return 1;
        }
        if (scene == F3 && runner_x == 0 && (keys & LEFT)) {
            cross_edge(E3, 224);
            return 1;
        }
    }
    if (runner_x == 0 && room->left && height == room->left_y && (keys & LEFT)) {
        if (scene == B4 && !(flag[HUNDRED] && flag[FIFTY] && flag[FIVE_HUNDRED])) {
            notice("CREDITS");
            return 1;
        }
        cross_edge(room->left, room->left == ARENA ? 220 : 224);
        return 1;
    }
    if (runner_x == 232 && room->right && height == room->right_y && (keys & RIGHT)) {
        cross_edge(room->right, 8);
        return 1;
    }
    return 0;
}
