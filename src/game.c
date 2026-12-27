typedef unsigned char u8;
typedef unsigned short u16;
#include "build/animation.h"
#include "build/screens.h"
#include "build/motion.h"

enum { RIGHT = 1, LEFT = 2, UP = 4, DOWN = 8, INVENTORY = 16, SPACE = 32,
       ACTION2 = 64, ACTION1 = 128, FIRE = 32, RUN = 64 };
enum { BRIDGE, LEDGE, ARENA, OPENING, CUBE, REPLAY, HELLO, CONRAD, TIME, IAN, WATCH };
enum { IDLE, WALK, LEAP = 5, DUCK, AIM, SHOOT_LOW, HANG, PULL, VAULT, FALL, LAND };
enum { DRONE = 56, BURST = 60, BOLT = 64, GREEN_BOLT = 66, HURT = 68, EDGE = 70,
       DROP_HANG = 72, RELEASE = 74, CATCH = 76, DROP_SWING = 78,
       LET_GO = 80, CROUCH_LAND = 82, REACH = 84, LONG_JUMP = 86,
       ROLL = 90, HOLOCUBE = 110 };
enum { HERO, LOWER, UPPER, PLASMA, ROUND, ITEM, PROP, EXTRA, SLOTS = ITEM + 6 };
enum { A1 = 11, D1, A2, C2, D2, E2, F2, A3, B3, C3, D3, E3, F3,
       A4, B4, C4, D4, E4, F4, A5, B5, C5, D5, B2, ROOM_COUNT };
enum { MUTANT = 112, ELDER = 116, INJURED = 118, LIFT = 120, ROCK = 122,
       CART = 124, SOCKET = 126, TELE = 128, CASH = 130, GUN = 132,
       MINE = 134, BEAM = 136, CARD = 138, ACID = 140, SPRINT = 142, DROP_ARMS = 166 };

extern volatile u8 v6_action_code, game_updates_required;
extern void load_scene(u8), wait_frame(void), compose(void);
extern void shot_sound(void), hit_sound(void), blast_sound(void);
extern void start_message(void), end_message(void);
extern void caption(const char *);
volatile u8 input_history[256];
extern const u8 sprite_bottom[];

u8 runner_x, scene, ready, pose, climbing, health;
u16 sprite_index;
// Keep the two landing comparisons separate on the register-limited 8080.
volatile u8 height;
u8 armor[2], drone_x[2];
u8 grounded, viewed, hop_held, walking;
u8 armed, action_held, crouched;
static u8 gun_ticks, turn_ticks, bend_ticks;
volatile u8 used_action;
static u8 keys, facing, stride, landing, climb_y, climb_x, old_height, entry_x, entry_y;
static signed char velocity;
static u8 tick, stun, cooldown, death, blast[2], patrol[2];
static u8 plasma_x, plasma_y, round_x, round_y, shooting_left, plasma_left;
static u8 descent, rolling, entry_roll, roll_stamp, deployed[2], run_frame, run_stamp, previous_keys;
static u8 clock_now, last_step, step_fraction, jump_start, jump_base, jump_mode, jump_distance;
static volatile u8 reset_clock;
static u8 combat_phase, step_from, now;
static u8 fall_start, fall_base, fall_steps, recovery_start, pull_start;
enum { STANDING = 1, FORWARD_JUMP, GAP_GRAB, RUN_LEAP, CLIMB_JUMP };
u16 previous[SLOTS], current[SLOTS];
u16 frames[SLOTS];
static u8 enemy_y[2], mutant[2], anchor[2], defeated[ROOM_COUNT];
static void draw_stage(void), stage_start(void), prompt(void), restart_stage(void);
static void travel(u8, u8, u8);

static void place(u8 slot, u8 x, u8 y, u16 index) {
    index += (x >> 2) & 1;
    frames[slot] = index;
    current[slot] = ((u16)(128 + (x >> 3)) << 8) | (u8)(y + sprite_bottom[index]);
}

static u16 jump_frame(void) {
    u8 age = clock_now - jump_start;
    if (jump_mode == RUN_LEAP)
        return AIRBORNE + (age < 3 * LEAP_TICKS ? 0 : age < 6 * LEAP_TICKS ? 4 :
                           age < 9 * LEAP_TICKS ? 8 : 12) + facing;
    if (pose == LAND) return LAND * 4 + facing;
    if (pose == DUCK) return BEND + facing;
    if (jump_mode == FORWARD_JUMP) {
        age -= JUMP_PREPARE;
        return AIRBORNE + (age < 7 ? 0 : age < 15 ? 4 : age < 23 ? 8 : 12) + facing;
    }
    if (jump_mode == GAP_GRAB) return LONG_JUMP + facing;
    if (scene == BRIDGE && !facing && jump_mode == STANDING) return REACH;
    return LEAP * 4 + facing;
}

// Isolate the word lookup so v6clang preserves the index when adding facing.
static u16 pull_frame(u8 index) {
    static const u16 frames_by_stage[] = {
        HANG * 4, HANG * 4, PULL * 4, VAULT * 4, PULL_BETWEEN,
        PULL_BETWEEN + 4, PULL_PLANT, PULL_STAND, PULL_STAND + 4
    };
    return frames_by_stage[index];
}

static u8 pose_frame(void) {
    return pose * 4 + facing;
}

static u16 runner_frame(void) {
    if (stun > 9 || death) return HURT;
    if (descent) return descent;
    if (rolling) {
        if (rolling < 5 && (u8)(clock_now - roll_stamp) >= 2 * ROLL_TICKS)
            return ROLL_BETWEEN + (rolling - 1) * 4 + facing;
        return ROLL + (rolling - 1) * 4 + facing;
    }
    if (climbing) return pull_frame(climbing - 1) + facing;
    if (grounded && gun_ticks && !(keys & FIRE) && !crouched)
        return DRAW_GUN + ((gun_ticks > 4) == armed ? 0 : 4) + facing;
    if (pose == LAND && landing)
        return TOUCHDOWN + ((u8)(clock_now - recovery_start) < 8 ? 0 : 4) + facing;
    if (jump_mode) return jump_frame();
    if (pose == FALL) return DROP_ARMS + facing;
    if (pose >= WALK && pose < LEAP) {
        if (armed) return GUN_WALK + (stride & 3) * 8 + facing;
        if (walking == 2) {
            if ((u8)(clock_now - run_stamp) >= (RUN_TICKS + 1) / 2)
                return RUN_BETWEEN + run_frame * 2 + facing;
            return SPRINT + run_frame + facing;
        }
        if ((u8)(clock_now - last_step) >= WALK_TICKS / 2)
            return WALK_BETWEEN + (stride & 3) * 8 + facing;
    }
    if (pose == DUCK && bend_ticks) return BEND + facing;
    if (pose == SHOOT_LOW && !(keys & FIRE))
        return (bend_ticks ? GUN_BEND : GUN_LOW) + facing;
    return pose_frame();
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
    u16 frame = runner_frame();
    u8 x = visual_x();
    if (x & 2) {
        if (frame >= WALK * 4 && frame < LEAP * 4) frame += 170 - WALK * 4;
        else if (frame >= SPRINT && frame < DROP_ARMS) frame += 186 - SPRINT;
        else if ((frame >= WALK_BETWEEN && frame < AIRBORNE) ||
                 (frame >= GUN_WALK && frame < DRAW_GUN)) frame += 4;
        else x = runner_x;
    }
    place(HERO, x, height, frame);
}

static u16 mutant_frame(u8 i) {
    u8 cell;
    if (blast[i]) cell = 15 - ((blast[i] - 1) >> 2);
    else if (deployed[i]) cell = mutant_attack[deployed[i]];
    else cell = mutant_idle[(tick >> 2) & 7];
    u16 frame = cell ? MUTANT_POSES + (cell - 1) * 4 : MUTANT;
    return frame + patrol[i];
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
                u16 frame = blast[i] ? BURST + (blast[i] <= 2 ? 2 : 0)
                                     : DRONE + (deployed[i] ? 2 : 0);
                if (mutant[i])
                    frame = mutant_frame(i);
                else if (!blast[i] && deployed[i] > DEPLOY_TICKS - 4)
                    frame = DEPLOYING + (deployed[i] <= DEPLOY_TICKS - 2 ? 2 : 0);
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
    gun_ticks = turn_ticks = bend_ticks = 0;
    grounded = 1;
}

static void enter(u8 room) {
    u8 i;
    u8 pit_x = room == BRIDGE && !height ? runner_x : 0;
    u8 crossing = (room == ARENA && scene != ARENA) || (room == LEDGE && scene == ARENA);
    ready = 0;
    scene = room;
    load_scene(room);
    for (i = 0; i < SLOTS; ++i) previous[i] = 0;
    if (room == REPLAY) start_message();
    if (room <= OPENING || room >= A1) {
        spawn();
        tick = combat_phase = 0;
        if (room <= OPENING && !crossing && !pit_x) health = 4;
        armor[0] = !(defeated[ARENA] & 1);
        armor[1] = !(defeated[ARENA] & 2);
        if (crossing) {
            runner_x = entry_x;
            height = entry_y;
            facing = entry_x > 128 ? 2 : 0;
        }
        if (pit_x) {
            runner_x = pit_x;
            height = fall_base = 211;
            grounded = 0;
            pose = FALL;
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
        if (pit_x) fall_start = game_updates_required;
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
    u8 age = clock_now - pull_start;
    if (age >= pull_times[climbing - 1]) ++climbing;
    if (climbing == 10) {
        runner_x = climb_x;
        height = climb_y;
        climbing = 0;
        hop_held = 1;
        grounded = 1;
        pose = IDLE;
        return;
    }
    u8 depth = pull_depth[age];
    height = climb_y - depth;
    if (depth <= 20 && facing) runner_x = climb_x + 8;
    if (depth <= 12) runner_x = facing ? climb_x + 4 : climb_x - 4;
    if (!depth) runner_x = climb_x;
    pose = climbing < 5 ? PULL : VAULT;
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

static void jump_to(u8 x, u8 y, u8 direction) {
    climb_x = x;
    climb_y = y;
    facing = direction;
    jump_mode = CLIMB_JUMP;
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
        for (u8 n = drop_times[i]; n; --n) {
            wait_frame();
            // The scripted drop blocks normal input processing.
            if ((descent == CATCH || descent == DROP_SWING) && (v6_action_code & UP)) {
                grab(LEDGE_GRAB, 93, 0);
                descent = 0;
                reset_clock = 1;
                return;
            }
        }
    }
    descent = 0;
    reset_clock = 1;
}

static void advance(void) {
    step_from = runner_x;
    if (facing) {
        if (runner_x && !(scene == BRIDGE && height == 174 && runner_x <= BRIDGE_HIGH_L))
            runner_x -= 4;
    } else if (runner_x < 232)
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
}

static void start_jump(void) {
    hop_held = 1;
    if (jump_mode != CLIMB_JUMP) jump_mode = (keys & RUN) ? FORWARD_JUMP : STANDING;
    if (walking == 2) jump_mode = RUN_LEAP;
    jump_start = clock_now;
    jump_base = height;
    jump_distance = 0;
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
    if (jump_base < HIGH && height >= jump_base + 30 && !armed) catch_ledge();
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
        // Keep descending until the hands, rather than the feet, reach the rim.
        if (distance(climb_x) > (facing ? 12 : 8)) advance();
        height -= 4;
        if (height <= HIGH - 37) grab(climb_x, HIGH, facing);
        return;
    }
    if (age < JUMP_PREPARE) {
        pose = age < JUMP_PREPARE - 8 ? LAND : DUCK;
        return;
    }
    age -= JUMP_PREPARE;
    if (jump_mode == FORWARD_JUMP) {
        // The standing launch traverses 60 pixels in 30 ticks.
        if (!(age & 1) && age < 30) advance();
        height = jump_base + (age == 30 ? 0 : forward_rise[age < 15 ? age : 30 - age]);
        velocity = age < 15 ? 1 : -2;
        return;
    }
    if (jump_mode == CLIMB_JUMP) {
        u8 apex = 6 * JUMP_TICKS;
        u8 target = facing ? climb_x + 12 : climb_x - 8;
        if (age >= apex + 5) {
            grab(climb_x, climb_y, facing);
            return;
        }
        if (age >= apex / 2 || distance(target) > 24) {
            if (runner_x < target) runner_x += 4;
            if (runner_x > target) runner_x -= 4;
        }
        if (age >= apex) {
            height += (climb_y - 37 - height + 1) >> 1;
            return;
        }
    }
    jump_height(age);
    if (scene == BRIDGE && jump_base == HIGH && runner_x <= BRIDGE_HIGH_R && age >= 14) {
        enter(viewed ? LEDGE : CUBE);
        return;
    }
}

static void fall_step(void) {
    // A one-storey fall takes roughly 0.4 seconds in the 35 s sequence.
    u8 age = clock_now - fall_start;
    // Limit steering by elapsed time, not the number of actors being drawn.
    u8 limit = 10;
    if (railing_room()) {
        if (fall_base == 93) limit = 5;
        if (fall_base == LOW) limit = 0;
    } else if (scene == BRIDGE && fall_base == 211) limit = 0;
    while (fall_steps < limit && fall_steps < (age >> 1)) {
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
    u8 old_facing = facing;
    if (!jump_mode && !rolling) {
        if (keys & LEFT) facing = 2;
        if (keys & RIGHT) facing = 0;
    }
    if (!grounded) {
        walking = 0;
        return;
    }
    if (!crouched && (keys & DOWN) && !(previous_keys & DOWN)) bend_ticks = 5;
    else if (bend_ticks) --bend_ticks;
    if (armed && !rolling) {
        if (keys & UP) crouched = 0;
        else if (keys & DOWN) crouched = 1;
    }
    if (!crouched || !(keys & (RIGHT | LEFT))) turn_ticks = 0;
    else if (old_facing != facing) turn_ticks = 9;
    else if (turn_ticks) --turn_ticks;
    // A direction pressed after crouching rolls; a simultaneous fire chord aims.
    u8 gun_roll = crouched && !turn_ticks && (!(keys & FIRE) ||
        (previous_keys & (FIRE | LEFT | RIGHT)) == FIRE);
    if (rolling || ((keys & (RIGHT | LEFT)) && (gun_roll ||
        (!armed && (keys & DOWN) && (scene == ARENA || scene >= A1)))))
        roll_step();
    if (rolling || crouched || (keys & DOWN)) {
        walking = 0;
        pose = DUCK;
    } else if ((keys & (RIGHT | LEFT)) || (walking == 2 && (keys & RUN))) {
        step();
        pose = WALK + (stride & 3);
    } else walking = 0;
}

// Keep these unsigned comparisons separate: the 8080 has no overflow
// flag for a signed range check spanning the midpoint of the screen.
static void split_floor(u8 left, u8 right, u8 shelf, u8 floor) {
    if ((runner_x >= left && runner_x <= right) || runner_x >= shelf) land(floor);
}

static void fall_out(void) {
    if (scene == D1 && fall_base == LOW) travel(D2, 60, HIGH);
    else if (scene == C5 && flag[BELT]) finish_stage();
    else if (scene >= A1) restart_stage();
    else if (railing_room() && runner_x >= BRIDGE_PIT_LEFT && runner_x <= BRIDGE_PIT_RIGHT)
        enter(BRIDGE);
    else spawn();
}

static void move(void) {
    old_height = height;
    if (climbing) {
        climb();
        return;
    }
    pose = IDLE;
    if (!rolling && scene >= A1 && interact()) return;
    if (grounded && !armed && scene == BRIDGE && !viewed && height == HIGH &&
        runner_x <= BRIDGE_HOLOCUBE + 16 && keys == RUN) {
        enter(CUBE);
        return;
    }
    if (grounded && !armed && keys == DOWN) {
        if (railing_room() && height == HIGH && runner_x >= OPENING_DESCENT && runner_x <= OPENING_HIGH_R) {
            descend();
            return;
        }
        if (railing_room() && height == 10 && runner_x <= OPENING_DROP) {
            enter(BRIDGE);
            return;
        }
    }
    ground_motion();
    if (!armed && !rolling && grounded && (keys & UP) && !(keys & RUN) && walking != 2) {
        if (scene >= A1) stage_climb();
        if (scene == ARENA && height == 10 && runner_x >= 92 && runner_x <= 128) {
            jump_to(104, 92, 2);
        }
        if (scene == ARENA && height == 92 && runner_x <= 64) {
            jump_to(40, 174, 2);
        }
        if (scene == BRIDGE && height == 91 && runner_x <= 96) {
            jump_to(64, 174, 2);
        }
        if (railing_room() && height == 10
            && runner_x + 20 >= LEDGE_GRAB && runner_x <= LEDGE_GRAB + 4) {
            jump_to(LEDGE_GRAB, 93, 0);
        }
    }
    if (jump_mode == CLIMB_JUMP && grounded) start_jump();
    else if (!armed && !rolling && grounded && !hop_held && (keys & UP)) start_jump();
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
    if (!height) {
        fall_out();
        return;
    }
    if (height >= 212) {
        if (scene == BRIDGE) enter(viewed ? LEDGE : CUBE);
        else {
            height = 211;
            velocity = -1;
        }
        return;
    }
    if (!jump_mode && !fall_base) velocity = -1;
    if (scene >= A1) {
        if (stage_floor()) return;
    } else if (railing_room()) {
        if (runner_x < OPENING_LOW_L && old_height == 10 && height == 10) {
            enter(BRIDGE);
            return;
        }
        split_floor(OPENING_HIGH_L, OPENING_HIGH_R, OPENING_UPPER_SHELF, HIGH);
        if (runner_x >= OPENING_MID_L && runner_x <= OPENING_MID_R) land(93);
        split_floor(OPENING_LOW_L, OPENING_LOW_R, OPENING_LOWER_SHELF, LOW);
        if (grounded && runner_x >= LEDGE_EXIT && (height == HIGH || height == LOW) && (keys & RIGHT)) {
            travel(ARENA, height == LOW ? ARENA_START : 8, height);
            return;
        }
    } else if (scene == BRIDGE) {
        if ((runner_x >= BRIDGE_HIGH_L && runner_x <= BRIDGE_HIGH_R) ||
            (runner_x >= BRIDGE_PIT_LEFT && runner_x <= BRIDGE_PIT_RIGHT)) land(HIGH);
        if (height < HIGH) {
            if (runner_x < BRIDGE_MID_L) runner_x = BRIDGE_MID_L;
            if (runner_x > BRIDGE_MID_R) runner_x = BRIDGE_MID_R;
            land(91);
        }
    } else {
        // The pillar spans both lower storeys; the bridge also has a left wall.
        if (height < HIGH) {
            if (runner_x > ARENA_LOW_R) runner_x = ARENA_LOW_R;
            if (height >= MID && runner_x < ARENA_MID_L) runner_x = ARENA_MID_L;
        }
        split_floor(ARENA_HIGH_L, ARENA_HIGH_R, ARENA_RIGHT_SHELF, HIGH);
        if (runner_x >= ARENA_MID_L && runner_x <= ARENA_MID_R) land(92);
        if (runner_x >= ARENA_LOW_L && runner_x <= ARENA_LOW_R) land(10);
        if (!runner_x && grounded && (height == LOW || height == HIGH) && (keys & LEFT)) {
            travel(LEDGE, 224, height);
            return;
        }
        if (runner_x >= ARENA_EXIT && grounded && height == HIGH && (keys & RIGHT)) {
            travel(D1, 8, 174);
            return;
        }
    }
    if (!grounded) {
        if (jump_mode && height == jump_base && velocity < 0) {
            if (scene == ARENA && height == HIGH &&
                (jump_mode == FORWARD_JUMP || jump_mode == RUN_LEAP)) {
                climb_x = facing ? ARENA_HIGH_R : ARENA_RIGHT_SHELF;
                if (distance(climb_x) <= 20) {
                    jump_mode = GAP_GRAB;
                    return;
                }
            }
            jump_mode = 0;
        }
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
        round_y = crouched ? height : height + 9;
        shot_sound();
    }
    if (armed && grounded && !climbing && !rolling && (pose == IDLE || pose == DUCK || (keys & FIRE)))
        pose = crouched ? SHOOT_LOW : AIM;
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
                blast[i] = mutant[i] ? 16 : BLAST_TICKS;
                if (mutant[i]) hit_sound();
                else blast_sound();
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
            if (mutant[i]) {
                if (blast[i] == 1) continue;
                if (blast[i] == 13 || blast[i] == 9)
                    drone_x[i] += patrol[i] ? -4 : 4;
            }
            --blast[i];
            continue;
        }
        if (!armor[i]) continue;
        if (mutant[i]) {
            patrol[i] = runner_x < drone_x[i] ? 0 : 2;
        } else if (scene >= A1 && !deployed[i] && !(tick & (PATROL_TICKS - 1))) {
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
    if (scene >= A1 && (raw & INVENTORY) && !last_extra) inspect_item();
    last_extra = raw & INVENTORY;
    if (gun_ticks) --gun_ticks;
    if ((raw & ACTION1) && !action_held) {
        armed ^= 1;
        gun_ticks = 8;
        crouched = walking = 0;
    }
    action_held = raw & ACTION1;
    keys = raw & (RIGHT | LEFT | UP | DOWN);
    if (raw & ACTION2) keys |= armed ? FIRE : RUN;
    else used_action = 0;
    if (!(keys & (RIGHT | LEFT | RUN))) walking = 0;
    if (grounded && !(keys & UP)) hop_held = 0;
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
            controls(input_history[clock_now++]);
            update();
        } while (!reset_clock && clock_now != now);
        if (!reset_clock) render();
    }
}
