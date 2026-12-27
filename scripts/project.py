"""Shared editor schema and deterministic JSON-to-8080 build step (no Qt needed)."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src"
BUILD = ROOT / "build"
STAGES = "A1 D1 A2 C2 D2 E2 F2 A3 B3 C3 D3 E3 F3 A4 B4 C4 D4 E4 F4 A5 B5 C5 D5 B2".split()
SPECIAL = ["OPENING", "LEDGE", "BRIDGE", "ARENA"]
LEVELS = (10, 92, 174)
FORWARD_RISE = (1, 2, 4, 6, 7, 8, 9, 10, 11, 11, 12, 12, 13, 13, 13, 13)
ICONS = dict(zip("MUTANT ELDER INJURED LIFT ROCK CART SOCKET TELE CASH GUN MINE BEAM CARD ACID".split(),
                 [112, *range(116, 142, 2)]))
ACTIONS = ("STONE DOOR CARTRIDGE BRIDGE_ON LIFT_ON TELEPORTER RESCUED ID_CARD SWITCH "
           "HUNDRED KEY FIFTY FIVE_HUNDRED UNLOCKED BELT SENSOR EAST_LIFT SAVE GENERATOR "
           "DOWN_EXIT UP_EXIT LIFT_UP LIFT_DOWN").split()
EXIT_ROOMS = {"DOWN_EXIT": {"D1", "D2", "A1", "A2", "E2", "B3", "A4"},
              "UP_EXIT": {"A2", "A3", "E3", "B4"}}


def actions_for(room):
    return [action for action in ACTIONS if action not in EXIT_ROOMS or room in EXIT_ROOMS[action]]


def destinations(room, side):
    return ["0", *STAGES] + (["ARENA"] if room == "D1" and side == 0 else [])


def supported(data, name, x, y):
    room = data[name]
    if name == "C5" and y == 92:
        return x <= room["objects"]["Pit left"] or x >= room["objects"]["Pit right"]
    if name in ("D1", "ARENA") and y == 174 and x >= room["objects"]["Right shelf"]:
        return True
    start, end = room["floors"][LEVELS.index(y)]
    return start <= x <= end


def check_edge(data, name, side, target, y):
    source = 232 if side else 0
    entry = 220 if target == "ARENA" else 8 if side else 224
    check(target != "ARENA" or y == 174, "D1: C1 return requires the high shelf")
    for room, x in ((name, source), (target, entry)):
        check(supported(data, room, x, y),
              f"{name} -> {target}: no floor in {room} at X {x}, height {y}")


LIMITS = {
    "walk_ticks": (4, 20), "run_rate": (7, 24), "run_ticks": (1, 12), "jump_prepare": (8, 70),
    "leap_ticks": (2, 6),
    "jump_ticks": (2, 6), "landing_ticks": (1, 100),
    "fall_ticks": (1, 4), "roll_ticks": (1, 6), "hit_radius": (4, 24),
    "shot_speed": (4, 20), "plasma_speed": (4, 20), "fire_delay": (5, 40),
    "deploy_ticks": (8, 30), "blast_ticks": (3, 30), "patrol_ticks": (2, 16),
}
ARRAYS = {"jump_arc": (13, 0, 37), "pull_times": (9, 0, 220), "drop_times": (8, 1, 150),
          "leap_arc": (13, 0, 37), "leap_distance": (13, 0, 112)}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def number(n, lo, hi, name):
    check(type(n) is int and lo <= n <= hi, f"{name}: expected {lo} to {hi}, got {n}")


def macro(name):
    return name.upper().replace(" ", "_")


def motion_ticks(values, period, grid=1):
    """Interpolate editor keyframes without landing before the last tick."""
    samples = []
    for start, end in zip(values, values[1:]):
        for tick in range(period):
            value = start * (period - tick) + end * tick
            samples.append((value + period - 1) // period // grid * grid)
    return samples + [values[-1]]


def pull_depths(times):
    # Align the hands to the lip during the pull, then keep the feet planted.
    anchors = [0, times[1], times[2], (times[3] + times[4]) // 2,
               (times[4] + times[5]) // 2, times[5]]
    depths = [37, 36, 31, 18, 9, 0]
    samples = []
    for i, (a, b) in enumerate(zip(anchors, anchors[1:])):
        samples.extend(motion_ticks(depths[i:i+2], b-a)[:-1])
    return samples + [0] * (times[-1] - len(samples) + 1)


MUTANT_IDLE = [0, 0, 1, 2, 3, 2, 1, 0]


def mutant_attack(duration):
    # Indexed by remaining deployment time on the 8080, including the firing update.
    cells = [4, 4, 5, 5, 6, 6, 7, 8, 8, 6, 9, 10, 11, 11, 10, 9]
    return (cells + [6] * duration)[:duration]


def animation_header(data):
    lines = ["static const u8 forward_rise[] = {" + ",".join(map(str, FORWARD_RISE)) + "};"]
    for key, (lo, hi) in LIMITS.items():
        number(data[key], lo, hi, key)
        lines.append(f"#define {macro(key)} {data[key]}")
    check(data["patrol_ticks"] in (2, 4, 8, 16), "Patrol period must be 2, 4, 8 or 16")
    attack = mutant_attack(data["deploy_ticks"])
    lines.append("static const u8 mutant_idle[] = {" + ",".join(map(str, MUTANT_IDLE)) + "};")
    lines.append("static const u8 mutant_attack[] = {0," + ",".join(map(str, reversed(attack))) + "};")
    for key in ("shot_speed", "plasma_speed"):
        check(data[key] % 4 == 0, f"{key}: sprite motion requires four-pixel steps")
    for key, (length, lo, hi) in ARRAYS.items():
        values = data[key]
        check(len(values) == length, f"{key} needs {length} values")
        for n in values:
            number(n, lo, hi, key)
        if key == "jump_arc":
            values = motion_ticks(values, data["jump_ticks"])
        elif key.startswith("leap_"):
            values = motion_ticks(values, data["leap_ticks"], 4 if key == "leap_distance" else 1)
        lines.append(f"static const u8 {key}[] = {{{','.join(map(str, values))}}};")
    for key in ("jump_arc", "leap_arc"):
        arc = data[key]
        check(arc[-1] == 0 and min(arc[:-1]) > 0, f"{key}: only the final sample must be zero")
    travel = data["leap_distance"]
    check(travel[0] == 0 and travel == sorted(travel) and all(x % 4 == 0 for x in travel),
          "Leap distance must start at zero and move forward in four-pixel steps")
    times = data["pull_times"]
    check(times[0] == 0 and sorted(set(times)) == times, "Pull times must increase from zero")
    lines.append("static const u8 pull_depth[] = {" + ",".join(map(str, pull_depths(times))) + "};")
    # Slots refer to pairs of normal and four-pixel-shifted masked sprites.
    for key, dest in data["frames"].items():
        src = int(key)
        number(dest, 0, 168, "Frame")
        check(src in range(0, 170, 2) and dest in range(0, 170, 2), "Invalid frame pair")
    return "\n".join(lines) + "\n"


def screen_headers(data):
    definitions, rooms, enemies, points = [], [], [], []
    check(set(data) == set(STAGES + SPECIAL), "Expected all game screens")
    for name in SPECIAL + STAGES:
        room = data[name]
        spans = data["OPENING" if name == "LEDGE" else name]["floors"]
        check(len(spans) == 3, f"{name}: expected three floor rows")
        for level, (start, end) in zip(("LOW", "MID", "HIGH"), spans):
            if start != 255:
                number(start, 0, 232, name)
                number(end, start, 232, name)
                check(start % 4 == end % 4 == 0, f"{name}: align platforms to four pixels")
            if name in SPECIAL or name == "D1":
                definitions.extend([f"#define {name}_{level}_L {start}", f"#define {name}_{level}_R {end}"])
        objects = room.get("objects", {})
        if name == "D1":
            check(max(spans[1][1], spans[2][1]) <= 220 and spans[2][1] + 8 <= objects["Right shelf"],
                  "D1: leave room for a hang (right edges <= 220) and a gap between high shelves")
        if name == "C5":
            check(objects["Pit left"] + 8 <= objects["Pit right"], "C5: leave a gap between pit edges")
        if name == "BRIDGE":
            opening = data["OPENING"]
            check(spans[2][1] < objects["Pit left"] <= opening["floors"][0][1] + 4
                  and objects["Pit right"] >= opening["objects"]["Lower shelf"] - 4,
                  "B2: the upper landing must cover the B1 pit")
        for key, x in objects.items():
            number(x, 0, 232, name)
            if key in ("Mist", "Grab"):
                check(x >= 12, f"{name}: {key} needs 12 pixels on the left")
            check(x % 4 == 0 and re.fullmatch("[A-Za-z ]+", key), f"{name}: invalid {key}")
            definitions.append(f"#define {name}_{macro(key)} {x}")
        if name in SPECIAL:
            continue
        left, right = room["exits"]
        for side, (target, y) in enumerate((left, right)):
            check((target == "0" and y == 0) or
                  (target != "0" and target in destinations(name, side) and y in LEVELS),
                  f"{name}: invalid exit")
            if target != "0":
                check_edge(data, name, side, target, y)
        rooms.append([left[0], right[0], left[1], right[1], *sum(spans, [])])
        check(len(room["enemies"]) <= 2, f"{name}: only two enemy slots")
        for slot, (x, y, human) in enumerate(room["enemies"]):
            check(x in range(8, 225, 4) and y in LEVELS and human in (0, 1), f"{name}: invalid enemy")
            enemies.append([name, slot, x, y, human])
        icons = 0
        for x, y, action, icon, label in room["points"]:
            check(x in range(0, 233, 4) and y in LEVELS, f"{name}: invalid quest position")
            check(action in actions_for(name) and (icon == "0" or icon in ICONS), f"{name}: invalid action/icon")
            check(re.fullmatch("[A-Z0-9 ]{1,28}", label), f"{name}: label needs 1-28 uppercase letters, digits or spaces")
            check(not (action == "LIFT_UP" and y == 174 or action == "LIFT_DOWN" and y == 10),
                  f"{name}: lift outside screen")
            icons += icon != "0"
            points.append([name, x, y, action, icon, json.dumps(label)])
        limit = 0 if name == "C3" else 1 if name in ("F3", "B3", "C4", "B5", "D4") else 2
        check(icons <= limit, f"{name}: maximum {limit} quest icons; use 0 for invisible triggers")
    check_edge(data, "E3", 1, "F3", 174)
    check_edge(data, "F3", 0, "E3", 174)
    for y, shelf in ((10, "Lower shelf"), (174, "Upper shelf")):
        check(data["OPENING"]["objects"][shelf] <= min(224, data["LEDGE"]["objects"]["Exit"]),
              f"B1: {shelf} must support the C1 crossing")
        entry = data["ARENA"]["objects"]["Start"] if y == 10 else 8
        check(supported(data, "ARENA", 0, y) and supported(data, "ARENA", entry, y),
              f"C1: missing left entrance at height {y}")
    result = {"screens.h": "\n".join(definitions) + "\n"}
    for key, tag, rows in (("rooms", "Room", rooms), ("encounters", "Enemy", enemies),
                           ("points", "Point", points)):
        body = "".join("    {" + ",".join(map(str, row)) + "},\n" for row in rows)
        result[key + ".inc"] = f"static const {tag} {key}[] = {{\n" + body + "};\n"
    return result


def load(name):
    return json.loads((SOURCE / f"{name}.json").read_text(encoding="utf-8"))


if __name__ == "__main__":
    files = screen_headers(load("screens"))
    files["animation.h"] = animation_header(load("animation"))
    for filename, text in files.items():
        (BUILD / filename).write_text(text, encoding="ascii")
