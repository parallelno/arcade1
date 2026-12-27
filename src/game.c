typedef unsigned char u8;
typedef unsigned short u16;
#include "build/animation.h"
#include "build/screens.h"

enum { RIGHT = 1, LEFT = 2, UP = 4, DOWN = 8, JUMP = 16, SPACE = 32,
       ACTION2 = 64, ACTION1 = 128, FIRE = 32, RUN = 64 };
enum { BRIDGE, LEDGE, ARENA, OPENING, CUBE, REPLAY, HELLO, CONRAD, TIME, IAN, WATCH };
enum { IDLE, WALK, LEAP = 5, DUCK, AIM, SHOOT_LOW, HANG, PULL, VAULT, FALL, LAND };
enum { DRONE = 56, BURST = 60, BOLT = 64, GREEN_BOLT = 66, HURT = 68, EDGE = 70,
       DROP_HANG = 72, RELEASE = 74, CATCH = 76, DROP_SWING = 78,
       LET_GO = 80, CROUCH_LAND = 82, REACH = 84, LONG_JUMP = 86, SWING = 88,
       ROLL = 90, HOLOCUBE = 110 };
enum { HERO, LOWER, UPPER, PLASMA, ROUND, ITEM, PROP, EXTRA, SLOTS = ITEM + 6 };
enum { A1 = 11, D1, A2, C2, D2, E2, F2, A3, B3, C3, D3, E3, F3,
       A4, B4, C4, D4, E4, F4, A5, B5, C5, D5, B2, ROOM_COUNT };
enum { MUTANT = 112, ELDER = 116, INJURED = 118, LIFT = 120, ROCK = 122,
       CART = 124, SOCKET = 126, TELE = 128, CASH = 130, GUN = 132,
       MINE = 134, BEAM = 136, CARD = 138, ACID = 140, SPRINT = 142, DROP_ARMS = 166 };

extern volatile u8 v6_action_code, game_updates_required;
extern void load_scene(u8), wait_frame(void), compose(void);
extern void shot_sound(void), hit_sound(void), blast_sound(void), step_sound(void);
extern void start_message(void), end_message(void);
extern void caption(const char *);
volatile u8 input_history[256], extra_history[256];
extern const u8 sprite_bottom[];

u8 runner_x, scene, ready, sprite_index, pose, climbing, health;
// Keep the two landing comparisons separate on the register-limited 8080.
volatile u8 height;
u8 armor[2], drone_x[2];
u8 grounded, viewed, hop_held, walking;
u8 armed, action_held;
static u8 keys, facing, stride, landing, climb_y, climb_x, old_height;
static signed char velocity;
static u8 tick, stun, cooldown, death, blast[2], patrol[2];
static u8 plasma_x, plasma_y, round_x, round_y, shooting_left, plasma_left;
static u8 descent, rolling, entry_roll, roll_stamp, deployed[2], run_frame, run_stamp, previous_keys;
static u8 clock_now, last_step, step_fraction, jump_start, jump_base, jump_mode, jump_distance;
static volatile u8 reset_clock;
static u8 combat_phase, step_from, extra_keys, now;
static u8 fall_start, fall_base, fall_steps, recovery_start, pull_start;
enum { STANDING = 1, FORWARD, GAP_GRAB, RUN_LEAP };
u16 previous[SLOTS], current[SLOTS];
u8 frames[SLOTS];
static u8 enemy_y[2], mutant[2], anchor[2], defeated[ROOM_COUNT];
static void draw_stage(void), stage_start(void), prompt(void), restart_stage(void);
static void travel(u8, u8, u8);

static void place(u8 slot, u8 x, u8 y, u8 index) {
    index += (x >> 2) & 1;
    if (index < 170) index = sprite_map[index];
    frames[slot] = index;
    current[slot] = ((u16)(128 + (x >> 3)) << 8) | (u8)(y + sprite_bottom[index]);
}

static u8 runner_frame(void) {
    if (stun > 9 || death) return HURT;
    if (jump_mode == STANDING && scene != BRIDGE && (pose == LEAP || pose == FALL))
        return LEAP * 4 + facing;
    if (!jump_mode && pose == FALL) return DROP_ARMS + facing;
    if (rolling) return ROLL + (rolling - 1) * 4 + facing;
    if ((keys & RUN) && pose >= WALK && pose < LEAP) return SPRINT + run_frame + facing;
    if (descent) return descent;
    if (scene == OPENING && pose == DUCK) return EDGE;
    if (!facing) {
        if (scene == BRIDGE && pose == LEAP) return REACH;
        if (climbing == 2) return SWING;
        if ((pose == LEAP || pose == FALL) && jump_mode != STANDING) return LONG_JUMP;
    }
    return pose * 4 + facing;
}

static u8 visual_x(void) {
    // Keep collision and editor anchors on their four-pixel grid. Show the
    // first half of a stride immediately, then settle on its endpoint.
    if (!walking || !grounded || pose < WALK || pose >= LEAP) return runner_x;
    if (walking == 2 ? step_fraction >= 25 : (u8)(clock_now - last_step) >= WALK_TICKS / 2)
        return runner_x;
    if (runner_x == step_from + 4) return runner_x - 2;
    if (step_from == runner_x + 4) return runner_x + 2;
    return runner_x;
}

static void place_runner(void) {
    u8 frame = runner_frame(), x = visual_x();
    if (x & 2) {
        if (frame >= WALK * 4 && frame < LEAP * 4) frame += 170 - WALK * 4;
        else if (frame >= SPRINT && frame < DROP_ARMS) frame += 186 - SPRINT;
        else x = runner_x;
    }
    place(HERO, x, height, frame);
}

static void render(void) {
    u8 i;
    for (i = 0; i < SLOTS; ++i) current[i] = 0;
    place_runner();
    if (scene == BRIDGE && !viewed) place(LOWER, BRIDGE_HOLOCUBE, 174, HOLOCUBE);
    if (scene == ARENA || scene >= A1) {
        if (scene >= A1) draw_stage();
        for (i = 0; i < 2; ++i) {
            if (blast[i] || armor[i]) {
                u8 frame = blast[i] ? BURST + (blast[i] <= 2 ? 2 : 0)
                                    : DRONE + (deployed[i] ? 2 : 0);
                if (mutant[i] && !blast[i])
                    frame = runner_x < drone_x[i] ? MUTANT : MUTANT + 2;
                place(LOWER + i, drone_x[i], enemy_y[i], frame);
            }
        }
        if (plasma_y) place(PLASMA, plasma_x, plasma_y, GREEN_BOLT);
    }
    if (round_y) place(ROUND, round_x, round_y, BOLT);

    compose();
    if (scene >= A1) prompt();
}

static void spawn(void) {
    runner_x = scene == OPENING ? OPENING_START : scene == BRIDGE ? (viewed ? BRIDGE_HOLOCUBE : BRIDGE_START) :
               scene == LEDGE ? LEDGE_START : ARENA_START;
    height = scene == BRIDGE || scene == OPENING ? 174 : 10;
    velocity = 0;
    facing = pose = climbing = landing = stun = cooldown = death = 0;
    plasma_y = round_y = descent = hop_held = rolling = previous_keys = 0;
    walking = jump_mode = fall_base = fall_steps = 0;
    grounded = 1;
}

static void enter(u8 room) {
    u8 i;
    u8 backtrack = scene == D1 && room == ARENA;
    ready = 0;
    scene = room;
    load_scene(room);
    for (i = 0; i < SLOTS; ++i) previous[i] = 0;
    if (room == REPLAY) start_message();
    if (room <= OPENING || room >= A1) {
        spawn();
        tick = combat_phase = 0;
        if (room <= OPENING && !backtrack) health = 4;
        armor[0] = armor[1] = 1;
        if (backtrack) {
            runner_x = 220;
            height = 174;
            facing = 2;
            armor[0] = armor[1] = 0;
        }
        deployed[0] = deployed[1] = 0;
        drone_x[0] = ARENA_LOWER_BOT;
        drone_x[1] = ARENA_UPPER_BOT;
        enemy_y[0] = 10;
        enemy_y[1] = 174;
        mutant[0] = mutant[1] = 0;
        blast[0] = blast[1] = patrol[0] = patrol[1] = 0;
        if (room >= A1) stage_start();
        rolling = entry_roll;
        entry_roll = 0;
        roll_stamp = game_updates_required;
        render();
    }
    ready = 1;
    reset_clock = 1;
}

static void grab(u8 x, u8 y, u8 direction) {
    climb_x = x;
    climb_y = y;
    facing = direction;
    height = y - 37;
    runner_x = direction ? x + 12 : x - 8;
    grounded = 0;
    velocity = 0;
    jump_mode = fall_base = fall_steps = 0;
    pose = HANG;
    climbing = 1;
}

static void climb(void) {
    if (keys & DOWN) {
        climbing = 0;
        velocity = -2;
        fall_base = height;
        fall_start = clock_now;
        pose = FALL;
        return;
    }
    if (climbing == 1 && !(keys & UP)) return;
    if (climbing == 1) pull_start = clock_now;
    // The pull from the bridge to the upper shelf takes about 2.3 seconds.
    if ((u8)(clock_now - pull_start) < pull_times[climbing - 1]) return;
    ++climbing;
    if (climbing <= 3) return;
    height += 5;
    if (climbing < 7) pose = PULL;
    else {
        pose = VAULT;
        runner_x = climb_x;
    }
    if (climbing == 10) {
        height = climb_y;
        climbing = 0;
        grounded = 1;
        pose = LAND;
    }
}

static void land(u8 floor) {
    if (old_height >= floor && height <= floor) {
        height = floor;
        grounded = 1;
        fall_steps = 0;
        if (velocity < -1 || jump_mode) {
            landing = jump_mode == STANDING ? LANDING_TICKS : 22;
            recovery_start = clock_now;
        }
        jump_mode = fall_base = 0;
        velocity = 0;
    }
}

#include "stage.h"

// The first drop spans two ledges. Each row is X, height and pose.
static void descend(void) {
    static const u8 poses[][3] = {
        {76, 174, EDGE}, {80, 121, DROP_HANG},
        {84, 115, RELEASE}, {92, 80, RELEASE},
        {100, 49, CATCH}, {80, 47, DROP_SWING},
        {92, 39, LET_GO}, {96, 10, CROUCH_LAND}
    };
    for (u8 i = 0; i < sizeof poses / sizeof poses[0]; ++i) {
        runner_x = poses[i][0];
        height = poses[i][1];
        descent = poses[i][2];
        render();
        for (u8 n = drop_times[i]; n; --n) wait_frame();
    }
    descent = 0;
    reset_clock = 1;
}

static void advance(void) {
    step_from = runner_x;
    if (facing) {
        if (runner_x && !(scene == BRIDGE && height == 174 && runner_x <= BRIDGE_HIGH_L))
            runner_x -= 4;
    } else if (runner_x < 232 && !(scene == OPENING && height == 174 && runner_x >= OPENING_HIGH_R))
        runner_x += 4;
}

static void roll_step(void) {
    if (rolling) {
        if ((u8)(clock_now - roll_stamp) < ROLL_TICKS * 3) return;
        roll_stamp += ROLL_TICKS * 3;
        if (++rolling > 5) {
            rolling = 0;
            return;
        }
    } else {
        rolling = 1;
        roll_stamp = clock_now;
        walking = 0;
    }
    advance();
}

static void step(void) {
    u8 elapsed = clock_now - last_step;
    if (keys & RUN) {
        // Four-pixel steps per second, accumulated against the 50 Hz clock.
        if (walking != 2) {
            step_fraction = 0;
            run_stamp = clock_now;
            run_frame = 0;
            advance();
        } else {
            step_fraction += elapsed * RUN_RATE;
            while (step_fraction >= 50) {
                advance();
                step_fraction -= 50;
            }
        }
        walking = 2;
        last_step = clock_now;
        while ((u8)(clock_now - run_stamp) >= RUN_TICKS) {
            run_stamp += RUN_TICKS;
            run_frame += 4;
            if (run_frame == 24) run_frame = 0;
        }
    } else {
        // 48 pixels in two seconds, rounded to four-pixel sprite steps.
        if (walking != 1) step_fraction = 0;
        u8 period = step_fraction == 2 ? WALK_TICKS + 1 : WALK_TICKS;
        if (walking == 1 && elapsed < period) return;
        last_step = walking == 1 ? last_step + period : clock_now;
        if (++step_fraction == 3) step_fraction = 0;
        walking = 1;
        advance();
    }
    ++stride;
    if (scene == LEDGE && !(stride & 7)) step_sound();
}

static void start_jump(void) {
    hop_held = 1;
    jump_mode = (keys & (RIGHT | LEFT)) ? FORWARD : STANDING;
    if (walking == 2) jump_mode = RUN_LEAP;
    if (scene == ARENA && height == 174 && runner_x <= 60 && !facing && ((keys & RIGHT) || walking == 2))
        jump_mode = GAP_GRAB;
    jump_start = clock_now;
    jump_base = height;
    jump_distance = walking && jump_mode == FORWARD ? 4 : 0;
    grounded = walking = 0;
}

static void running_leap(u8 age) {
    if (age > 12 * LEAP_TICKS) age = 12 * LEAP_TICKS;
    while (jump_distance < leap_distance[age]) {
        advance();
        jump_distance += 4;
    }
    height = jump_base + leap_arc[age];
    velocity = age >= 6 * LEAP_TICKS ? -2 : 1;
}

// Isolate the bounded index: v6clang otherwise zeroes it at the branch merge.
static void jump_height(u8 age) {
    if (age > 12 * JUMP_TICKS) age = 12 * JUMP_TICKS;
    height = jump_base + jump_arc[age];
    velocity = age >= 7 * JUMP_TICKS ? -2 : 1;
}

static void jump_step(void) {
    // Feet tracked in frames 375-396 and 476-497, rescaled from 192 to 256 lines.
    u8 age = clock_now - jump_start;
    if (jump_mode == RUN_LEAP) {
        running_leap(age);
        return;
    }
    if (jump_mode == GAP_GRAB) {
        // The C1 running leap ends below the rim, not on top of it.
        static const u8 reach[] = {180, 188, 191, 188, 177, 156, 137};
        u8 target = age >= 32 ? 116 : age * 4;
        while (jump_distance < target && runner_x < 116) {
            advance();
            jump_distance += 4;
        }
        u8 remaining = (116 - runner_x) >> 4;
        height = reach[remaining > 6 ? 0 : 6 - remaining];
        velocity = remaining > 2 ? 1 : -2;
        if (runner_x == 116) grab(124, 174, 0);
        return;
    }
    if (jump_mode == STANDING) {
        if (age < JUMP_PREPARE) {
            pose = age < JUMP_PREPARE - 8 ? LAND : DUCK;
            return;
        }
        age -= JUMP_PREPARE;
    } else {
        // A moving leap must still clear the B1 and C5 gaps.
        u8 distance = (age * 3 + 4) & 252;
        if (distance > JUMP_RANGE || age >= 12 * JUMP_TICKS) distance = JUMP_RANGE;
        while (jump_distance < distance) {
            advance();
            jump_distance += 4;
        }
    }
    jump_height(age);
    if (scene == BRIDGE && jump_base == 174 && age >= 14) {
        enter(viewed ? LEDGE : CUBE);
        return;
    }
}

static void fall_step(void) {
    // A one-storey fall takes roughly 0.4 seconds in the 35 s sequence.
    u8 age = clock_now - fall_start;
    // Limit steering by elapsed time, not the number of actors being drawn.
    while (fall_steps < 10 && fall_steps < (age >> 1)) {
        if (keys & (RIGHT | LEFT)) advance();
        ++fall_steps;
    }
    u8 sample = 0;
    while (sample < 15 && age >= (sample + 1) * FALL_TICKS) ++sample;
    static const u8 fall[] = {0,1,4,9,16,25,36,49,64,81,100,121,144,169,196,225};
    velocity = -2;
    u8 distance = fall[sample];
    height = distance < fall_base ? fall_base - distance : 0;
}

static void ground_motion(void) {
    if (!jump_mode && !rolling) {
        if (keys & LEFT) facing = 2;
        if (keys & RIGHT) facing = 0;
    }
    if (!grounded) {
        walking = 0;
        return;
    }
    // A simultaneous direction + crouch-fire aims; a later direction starts a gun roll.
    if (rolling || ((scene == ARENA || scene >= A1) && (keys & DOWN)
        && (keys & (RIGHT | LEFT)) && (!(keys & FIRE)
        || (previous_keys & (DOWN | FIRE | RIGHT | LEFT)) == (DOWN | FIRE))))
        roll_step();
    if (rolling || (keys & DOWN)) {
        walking = 0;
        pose = DUCK;
    } else if ((keys & (RIGHT | LEFT)) || (walking == 2 && (keys & RUN))) {
        step();
        pose = WALK + (stride & 3);
        if (walking == 2 && !facing && !(keys & (RIGHT | LEFT))) {
            if ((scene == LEDGE && height == LOW && runner_x + 8 >= LEDGE_LOW_R && runner_x <= LEDGE_LOW_R)
                || (scene == ARENA && height == HIGH && runner_x + 8 >= ARENA_HIGH_R && runner_x <= ARENA_HIGH_R))
                start_jump();
        }
    } else walking = 0;
}

static void move(void) {
    old_height = height;
    if (climbing) {
        climb();
        return;
    }
    pose = IDLE;
    if (!rolling && scene >= A1 && interact()) return;
    if (grounded && (keys & DOWN)) {
        if (scene == OPENING && height == 174 && runner_x >= OPENING_DESCENT) {
            descend();
            return;
        }
        if (scene == OPENING && height == 10 && runner_x <= OPENING_DROP) {
            enter(BRIDGE);
            return;
        }
        if (scene == BRIDGE && !viewed && height == 174 && runner_x <= BRIDGE_HOLOCUBE + 16) {
            enter(CUBE);
            return;
        }
    }
    ground_motion();
    if (!rolling && grounded && (keys & UP) && walking != 2) {
        if (scene >= A1 && stage_climb()) return;
        if (scene == ARENA && height == 10 && runner_x >= 92 && runner_x <= 128) {
            grab(104, 92, 2);
            return;
        }
        if (scene == ARENA && height == 92 && runner_x <= 64) {
            grab(40, 174, 2);
            return;
        }
        if (scene == BRIDGE && height == 91 && runner_x <= 96) {
            grab(64, 174, 2);
            return;
        }
        if (scene == LEDGE && height == 10 && !(keys & RIGHT)
            && runner_x + 20 >= LEDGE_GRAB && runner_x <= LEDGE_GRAB + 4) {
            grab(LEDGE_GRAB, 93, 0);
            return;
        }
    }
    if (!rolling && grounded && !hop_held && (keys & (UP | JUMP))) start_jump();
    grounded = 0;
    if (jump_mode) {
        jump_step();
        if (grounded || climbing || pose == LAND || pose == DUCK) return;
    } else if (fall_base) fall_step();
    else if (velocity < 0) {
        fall_base = height;
        fall_start = clock_now;
    }
    if (height == 0 && old_height >= LOW) height = 1;
    if (height == 0 || height >= 212) {
        if (velocity < 0 && scene == D1 && fall_base == LOW) travel(D2, 60, HIGH);
        else if (velocity < 0 && scene == C5 && flag[BELT]) finish_stage();
        else if (velocity < 0 && scene >= A1) restart_stage();
        else if (velocity < 0) spawn();
        else if (scene == BRIDGE) enter(viewed ? LEDGE : CUBE);
        else {
            height = 211;
            velocity = -1;
        }
        return;
    }
    if (!jump_mode && !fall_base) velocity = -1;
    if (scene >= A1) {
        if (stage_floor()) return;
    } else if (scene == OPENING) {
        if (runner_x < OPENING_LOW_L && old_height == 10 && height == 10) {
            enter(BRIDGE);
            return;
        }
        if (runner_x >= OPENING_HIGH_L && runner_x <= OPENING_HIGH_R) land(174);
        if (runner_x >= OPENING_MID_L && runner_x <= OPENING_MID_R) land(93);
        if (runner_x >= OPENING_LOW_L && runner_x <= OPENING_LOW_R) land(10);
    } else if (scene == BRIDGE) {
        if (runner_x >= BRIDGE_HIGH_L && runner_x <= BRIDGE_HIGH_R) land(174);
        if (runner_x >= BRIDGE_MID_L && runner_x <= BRIDGE_MID_R) land(91);
    } else if (scene == LEDGE) {
        if (runner_x >= LEDGE_EXIT && (height < 60 || old_height == 93)) {
            enter(ARENA);
            return;
        }
        if (runner_x >= LEDGE_MID_L && runner_x <= LEDGE_MID_R) land(93);
        if ((runner_x >= LEDGE_LOW_L && runner_x <= LEDGE_LOW_R) || runner_x >= LEDGE_RIGHT_SHELF) land(10);
    } else {
        if ((runner_x >= ARENA_HIGH_L && runner_x <= ARENA_HIGH_R) || runner_x >= ARENA_RIGHT_SHELF) land(174);
        if (runner_x >= ARENA_MID_L && runner_x <= ARENA_MID_R) land(92);
        if (runner_x >= ARENA_LOW_L && runner_x <= ARENA_LOW_R) land(10);
        if (runner_x >= ARENA_EXIT && height == 174 && !armor[0] && !armor[1]
            && !blast[0] && !blast[1]) {
            travel(D1, 8, 174);
            return;
        }
    }
    if (!grounded) {
        if (jump_mode && height == jump_base && velocity < 0) jump_mode = 0;
        if (!jump_mode && !fall_base) {
            fall_base = height;
            fall_start = clock_now;
        }
        pose = velocity < 0 ? FALL : LEAP;
    } else if (landing) {
        if (keys || (u8)(clock_now - recovery_start) >= landing) landing = 0;
        else pose = LAND;
    }
}

static u8 near(u8 a, u8 b) {
    return (u8)(a - b + HIT_RADIUS) <= 2 * HIT_RADIUS;
}

static void damage(void) {
    if (stun || death) return;
    hit_sound();
    stun = 13;
    if (!--health) death = 14;
}

static void shoot(void) {
    if (!combat_phase && cooldown) --cooldown;
    if (!rolling && !climbing && grounded && (keys & FIRE) && !cooldown && !round_y && stun < 10) {
        cooldown = FIRE_DELAY;
        shooting_left = facing;
        if (facing) round_x = runner_x < 12 ? 0 : runner_x - 12;
        else round_x = runner_x > 220 ? 232 : runner_x + 12;
        round_y = (keys & DOWN) ? height : height + 9;
        shot_sound();
    }
    if (armed && grounded && !climbing && !rolling && (pose == IDLE || pose == DUCK || (keys & FIRE)))
        pose = (keys & DOWN) ? SHOOT_LOW : AIM;
    if (combat_phase || !round_y || cooldown == FIRE_DELAY) return;
    if (shooting_left) round_x -= SHOT_SPEED;
    else round_x += SHOT_SPEED;
    if (round_x > 232) {
        round_y = 0;
        return;
    }
    if (scene == ARENA || scene >= A1) {
        for (u8 i = 0; i < 2; ++i) {
            if (!armor[i] || !near(round_x, drone_x[i])) continue;
            if (round_y != enemy_y[i] && !(mutant[i] && round_y == enemy_y[i] + 9)) continue;
            round_y = 0;
            if (mutant[i] || deployed[i]) {
                if (--armor[i]) return;
                defeated[scene] |= i + 1;
                blast[i] = BLAST_TICKS;
                blast_sound();
            }
            return;
        }
    }
}

static void enemies(void) {
    u8 i;
    for (i = 0; i < 2; ++i) {
        u8 floor = enemy_y[i];
        if (blast[i]) {
            --blast[i];
            continue;
        }
        if (!armor[i]) continue;
        if (scene >= A1 && !deployed[i] && !(tick & (PATROL_TICKS - 1))) {
            if (drone_x[i] >= anchor[i] + 8) patrol[i] = 1;
            if (drone_x[i] <= anchor[i] - 8) patrol[i] = 0;
            drone_x[i] += patrol[i] ? -4 : 4;
        } else if (scene == ARENA && !deployed[i] && !(tick & 3)) {
            if (drone_x[i] >= (i ? 192 : 84)) patrol[i] = 1;
            if (drone_x[i] <= (i ? 140 : 68)) patrol[i] = 0;
            drone_x[i] += patrol[i] ? -4 : 4;
        }
        if (deployed[i]) --deployed[i];
        if (!near(height, floor)) continue;
        if (near(runner_x, drone_x[i])) {
            damage();
            if (mutant[i]) continue;
            armor[i] = 0;
            defeated[scene] |= i + 1;
            blast[i] = BLAST_TICKS;
            blast_sound();
            continue;
        }
        if ((tick & 31) == 6) deployed[i] = DEPLOY_TICKS;
        if (!plasma_y && deployed[i] == DEPLOY_TICKS - 6) {
            plasma_x = drone_x[i];
            plasma_y = floor + 10;
            plasma_left = runner_x < plasma_x;
        }
    }
    if (plasma_y) {
        plasma_x += plasma_left ? -PLASMA_SPEED : PLASMA_SPEED;
        if (plasma_x > 232) plasma_y = 0;
        else {
            if (near(plasma_x, runner_x) && near(plasma_y, height + 10)
                && pose != DUCK && pose != SHOOT_LOW) {
                plasma_y = 0;
                damage();
            }
        }
    }
}

static void slide(void) {
    u8 start = game_updates_required;
    u8 held = v6_action_code & SPACE;
    while ((u8)(game_updates_required - start) < 100) {
        wait_frame();
        u8 pressed = v6_action_code & SPACE;
        if (pressed && !held) break;
        held = pressed;
    }
    if (scene == WATCH) {
        end_message();
        viewed = 1;
        enter(BRIDGE);
    } else enter(scene + 1);
    action_held = v6_action_code & ACTION1;
}

static void controls(u8 raw) {
    if ((raw & ACTION1) && !action_held) armed ^= 1;
    action_held = raw & ACTION1;
    keys = raw & (RIGHT | LEFT | UP | DOWN | JUMP);
    if (raw & ACTION2) keys |= armed ? FIRE : RUN;
    if (!(keys & (RIGHT | LEFT | RUN))) walking = 0;
    if (grounded && !(keys & (UP | JUMP))) hop_held = 0;
}

static void update(void) {
    if (++combat_phase == 3) combat_phase = 0;
    if (death) {
        if (!combat_phase && !--death) {
            if (scene >= A1) restart_stage();
            else enter(ARENA);
        }
        return;
    }
    if (!combat_phase) {
        ++tick;
        if (stun) --stun;
        if (label_time) --label_time;
    }
    move();
    if (reset_clock) return;
    previous_keys = keys;
    if (!grounded) rolling = 0;
    shoot();
    if (!combat_phase && (scene == ARENA || scene >= A1)) enemies();
}

void play(void) {
    enter(OPENING);
    for (;;) {
        if (scene >= CUBE && scene <= WATCH) {
            slide();
            continue;
        }
        // Discard time spent loading or playing a blocking sequence, not
        // interrupts received during ordinary drawing.
        if (reset_clock) {
            clock_now = game_updates_required;
            reset_clock = 0;
        }
        now = game_updates_required;
        if (now == clock_now) continue;
        do {
            controls(input_history[clock_now]);
            extra_keys = extra_history[clock_now++];
            update();
        } while (!reset_clock && clock_now != now);
        if (!reset_clock) render();
    }
}
