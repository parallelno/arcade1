"""Exercise the stock floppy boot and real keyboard through v6emul IPC."""

import re
import socket
import struct
import subprocess
import time
from pathlib import Path

import msgpack
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
TOOLS = ROOT / "tools" / "local"
EMULATOR = TOOLS / "v6emul" / "v6emul.exe"
symbols = {name: int(addr, 16) for addr, name in re.findall(
    r"^\s*([0-9a-f]+)\s+\w+\s+\w+\s+\d+\s+(\w+)\s*$",
    (BUILD / "arcade.map").read_text(), re.M)}


def check_running_jump():
    # Walk off the opening, leave the bridge and jump under the grab point.
    route = "21,AR:1.5,AD:.2,3.5,AL:2,6,AL:1.32,AD:.2,45,AU:.2,6,AR:1.33,"
    fields = ("scene", "ready", "grounded", "runner_x", "height")
    start = min(symbols[name] for name in fields) & ~15
    end = max(symbols[name] for name in fields) + 1
    for jump in ("[AR,AU]:.84", "[AR,Tab]:.12,AR:.72"):
        output = subprocess.check_output([
            EMULATOR, "--rom", BUILD / "arcade.rom", "--fdd", BUILD / "arcade.fdd",
            "--keystrokes", route + jump + ",.25", "--dump-memory", str(start), str(end)
        ], text=True)
        data = bytes.fromhex(" ".join(re.findall(r"^[\dA-F]{4}: (.*)$", output, re.M)))
        scene, ready, grounded, x, y = (data[symbols[name] - start] for name in fields)
        assert (scene, ready, grounded, y) == (1, 1, 1, 10) and 184 <= x < 228, (jump, output)


def check(sock):
    with sock.makefile("rb") as stream:
        def request(cmd, **data):
            packet = msgpack.packb(dict(cmd=cmd, data=data))
            sock.sendall(struct.pack("<I", len(packet)) + packet)
            size, = struct.unpack("<I", stream.read(4))
            reply = msgpack.unpackb(stream.read(size), raw=False)
            assert reply["ok"], reply
            return reply.get("data")

        def run(frames):
            request(50, haltExit=False, maxFrames=frames, maxCycles=0)

        def memory(addr, size):
            return bytes(request(93, addr=addr, len=size)["data"])

        def value(name):
            return memory(symbols[name], 1)[0]

        def key(code, down):
            request(47, scancode=code, action=int(down))

        def wait_room(scene):
            for _ in range(120):
                run(10)
                if value("ready") and value("scene") == scene:
                    run(3)
                    return
            raise AssertionError((scene, value("scene"), value("ready"), value("runner_x"),
                                  value("height"), request(24, driveIdx=0)))

        def until(name, condition, limit=200):
            for _ in range(limit):
                if condition(value(name)):
                    return
                run(1)
            raise AssertionError((name, value(name), value("scene"), value("height"),
                                  value("runner_x"), value("pose"), value("v6_action_code")))

        def tap(code):
            key(code, True)
            run(6)
            key(code, False)

        def arm(enabled):
            if value("armed") != enabled:
                key(0x20, True)
                until("armed", lambda n: n == enabled)
                key(0x20, False)
                until("action_held", lambda n: not n)

        def check_room(name):
            clean = (BUILD / f"{name}.raw").read_bytes()
            assert memory(0x58000, 32768) == clean, "background bank damaged"
            work = memory(0x68000, 32768)
            assert memory(0x8000, 32768) == work, "screen differs from composed frame"
            x, y = value("runner_x") // 8, value("height")
            changed = [i for i, byte in enumerate(work) if byte != clean[i]]
            assert len(changed) > 80 and all(
                x <= (i >> 8) % 32 < x + 3 and y <= i % 256 < y + 44 for i in changed
            ), "missing runner or stale pixels outside the current rectangle"

        def check_pixels(name):
            # Sample only completed presentations, never an in-flight blit.
            positions = memory(symbols["previous"], 22)
            if positions != memory(symbols["current"], 22):
                return None
            poses = memory(symbols["old_frames"], 11)
            requested = memory(symbols["frames"], 11)
            screen = memory(0x8000, 32768)
            if screen != memory(0x68000, 32768):
                return None
            expected = bytearray((BUILD / f"{name}.raw").read_bytes())
            for i, address in enumerate(struct.unpack("<11H", positions)):
                if not address:
                    continue
                index = poses[i]
                if index != requested[i]:
                    return None
                # Recompose from the editor sheets, not the packed column streams.
                shift = 2 if index >= 170 else 0
                if index >= 186:
                    index -= 186 - 142
                elif index >= 170:
                    index -= 170 - 4
                for base, sheet in [(142, "RUN"), (112, "WORLD"), (90, "ROLL"),
                                    (56, "EFFECTS"), (28, "ACTIONS"), (0, "POSES")]:
                    if index >= base:
                        break
                if 86 <= index < 90:
                    base, sheet = (58, "POSES") if index < 88 else (60, "ACTIONS")
                data = (BUILD / f"{sheet}.BIN").read_bytes()
                raw = np.frombuffer(data, np.uint8, 1056, (index - base) * 1056).reshape(4, 3, 44, 2)
                mask, ink = np.unpackbits(raw, axis=1).transpose(3, 0, 1, 2)
                bottom = int(np.nonzero(mask[0] == 0)[1].min())
                if bottom & 1 and (mask[0, :, -1] == 0).any():
                    bottom -= 1
                for x, y in zip(*np.nonzero(mask[0] == 0)):
                    col, bit = divmod(int(x) + shift, 8)
                    offset = address - 0x8000 - bottom + 256 * col + int(y)
                    for plane in range(4):
                        pos = offset + 8192 * plane
                        expected[pos] &= 255 ^ (128 >> bit)
                        expected[pos] |= int(ink[plane, x, y]) << (7 - bit)
            assert screen == expected, ("dirty frame mismatch", name, poses, positions)
            return poses[0]

        def frame():
            raw = request(-3)
            return Image.frombytes("RGBA", (raw["width"], raw["height"]), raw["pixels"])

        def capture(name):
            image = frame()
            image.save(BUILD / name)
            assert len(image.getcolors(256)) >= 12

        request(2)
        key(0x70, True)
        key(0x71, True)
        request(5)
        run(220)
        rom = (BUILD / "arcade.rom").read_bytes()
        assert memory(0x100, len(rom)) == rom, "firmware boot failed"
        key(0x70, False)
        key(0x71, False)
        request(6)
        for filled in range(0, 15, 2):
            for _ in range(120):
                run(1)
                strip = memory(0xE880, 16 * 256)[::256]
                if strip == b"\x01" + b"\xff" * filled + bytes(14 - filled) + b"\x80":
                    break
            else:
                raise AssertionError(("loading bar", filled, strip))
        wait_room(3)
        check_room("OPEN")
        capture("start.png")
        key(0x27, True)
        key(0xA5, True)
        shifts = set()
        for _ in range(24):
            run(1)
            index = check_pixels("OPEN")
            if index is not None:
                shifts.add((index & 1) * 4 + (2 if index >= 170 else 0))
        assert shifts == {0, 2, 4, 6}, shifts
        key(0xA5, False)
        until("runner_x", lambda x: x >= 76)
        key(0x27, False)
        tap(0x28)
        until("height", lambda y: y == 49)
        run(4)
        capture("catch.png")
        until("height", lambda y: y == 10)
        key(0x25, True)
        until("runner_x", lambda x: x <= 64)
        key(0x25, False)
        tap(0x28)
        wait_room(0)
        key(0x25, True)
        until("runner_x", lambda x: x <= 32)
        key(0x25, False)
        run(6)
        capture("bridge.png")
        check_room("BRIDGE")
        assert not value("setting_music")
        tap(0x28)
        wait_room(4)
        capture("pickup.png")
        assert memory(0x8000, 32768) == (BUILD / "CUBE.raw").read_bytes()
        run(78)
        assert value("scene") == 4
        until("scene", lambda n: n == 5, 24)
        wait_room(5)

        def check_assets():
            for name, addr in [("MUSIC", 0x78EE0), ("ACT0", 0x88000),
                               ("ACT1", 0x7A000), ("ACT2", 0x50400),
                               ("ACT3", 0x60400), ("ACT4", 0x70400), ("ACT5", 0x80400)]:
                blob = (BUILD / f"{name}.BIN").read_bytes()
                assert memory(addr, len(blob)) == blob, name

        check_assets()
        # The GC decoder primes 14 streams before playing sample zero.
        run(42)
        tick = value("v6_gc_buffer_idx")
        source = (BUILD / "MUSIC.raw").read_bytes()
        length, remainder = divmod(len(source), 14)
        assert not remainder and length % 256 == 0
        for reg in range(14):
            ring = memory(0x78000 + reg * 256, 256)
            stream_data = source[reg * length:(reg + 1) * length]
            recent = bytes(ring[i % 256] for i in range(tick - 32, tick))
            assert recent == stream_data[tick - 32:tick], f"AY register {reg} decoded incorrectly"
        tap(0x4D)  # M pauses AY only.
        run(3)
        assert not value("setting_music")
        paused = value("v6_gc_buffer_idx")
        run(16)
        assert value("v6_gc_buffer_idx") == paused
        tap(0x4D)
        run(3)
        assert value("setting_music") and value("v6_gc_buffer_idx") != paused
        for page, name in enumerate(("HELLO", "CONRAD", "TIME", "IAN", "WATCH"), 6):
            key(0x20, True)
            wait_room(page)
            run(12)
            assert value("scene") == page
            key(0x20, False)
            run(4)
            assert memory(0x8000, 32768) == (BUILD / f"{name}.raw").read_bytes()
            frame().save(BUILD / f"{name}.png")
        tap(0x20)
        wait_room(0)
        assert not value("setting_music") and value("viewed")
        assert not value("armed")
        key(0x27, True)
        run(6)
        key(0x27, False)
        run(6)
        assert value("runner_x") > 32
        check_room("BRIDGE")
        key(0x26, True)
        run(12)
        key(0x26, False)
        wait_room(1)
        capture("ledge.png")
        check_room("LEDGE")
        assert value("height") == 10
        # At 30 Hz both jumps in the reference take 21 frames in the air.
        # Test a tap and held input; neither should repeat before release.
        for hold in (6, 120):
            key(0x09, True)
            heights = []
            for n in range(120):
                run(1)
                heights.append(value("height"))
                if n + 1 == hold:
                    key(0x09, False)
                if hold == 6 and n == 52:
                    capture("apex.png")
            airborne = [n for n, h in enumerate(heights) if h > 10]
            assert 30 <= airborne[0] <= 36 and 34 <= len(airborne) <= 38, heights
            assert max(heights) == 43 and value("runner_x") == 64
            assert value("grounded") and value("pose") == 0
            print("Standing jump: rise", max(heights) - 10, "air frames", len(airborne))
            run(5)
        key(0x27, True)
        # The runner's violet trousers are the only bright violet in this lane.
        lane = (110, 194, 330, 246)
        violet = max(frame().crop(lane).getcolors(), key=lambda pair: pair[1][2] - pair[1][1])[1]
        for n in range(150):
            run(1)
            if n == 99:
                walked = value("runner_x") - 64
                assert 48 <= walked <= 52, walked
                print("Walking: pixels per 100 frames", walked)
            colors = frame().crop(lane).getcolors()
            assert any(rgb == violet and n > 12 for n, rgb in colors), "blank animation frame"
            if value("runner_x") >= 124:
                break
        assert 124 <= value("runner_x") <= 136
        key(0xA5, True)
        until("walking", lambda n: n == 2)
        key(0x27, False)
        until("jump_mode", lambda n: n == 4)
        key(0xA5, False)
        leap_x = value("runner_x")
        heights = []
        for _ in range(60):
            run(1)
            heights.append(value("height"))
            if value("grounded"):
                break
        assert 46 <= len(heights) <= 52 and max(heights) == 42, heights
        assert value("runner_x") == leap_x + 92 and value("height") == 10
        print("Running leap: travel 92, rise 32, frames", len(heights))
        key(0x27, True)
        until("scene", lambda s: s == 2)
        key(0x27, False)
        wait_room(2)
        capture("arena.png")
        until("deployed", lambda n: n > 0)
        run(6)
        capture("stunbot.png")
        until("plasma_y", lambda n: n > 0)
        checked = 0
        for _ in range(200):
            run(1)
            if check_pixels("ARENA") is not None:
                checked += 1
            if value("health") == 3:
                break
        assert value("health") == 3 and checked, ("plasma hit", checked)
        check_assets()
        assert memory(0x58000, 32768) == (BUILD / "ARENA.raw").read_bytes()
        until("ready", lambda n: n == 0, 650)
        wait_room(2)
        key(0x20, True)
        run(18)
        assert value("armed") and value("pose") == 7 and not value("round_y")
        key(0x20, False)
        key(0x28, True)
        until("deployed", lambda n: n > 0)
        until("deployed", lambda n: n == 0)
        key(0xA5, True)
        until("round_y", bool)
        assert value("round_y") == 10
        until("round_y", lambda y: y == 0)
        assert not value("deployed") and value("armor") == 1, "closed stunbot took damage"
        run(6)
        capture("fire.png")
        until("armor", lambda hp: hp == 0)
        key(0xA5, False)
        key(0x28, False)
        assert value("health") == 4
        roll_x = value("runner_x")
        key(0x28, True)
        key(0x27, True)
        until("rolling", lambda n: n == 3)
        key(0x28, False)
        key(0x27, False)
        run(4)
        capture("roll.png")
        until("rolling", lambda n: n == 0)
        assert value("runner_x") == roll_x + 20
        key(0x27, True)
        until("runner_x", lambda x: x >= 104, 280)
        key(0x27, False)
        key(0x26, True)
        until("climbing", lambda n: n > 0)
        until("climbing", lambda n: n == 0)
        key(0x26, False)
        assert value("height") == 92
        key(0x25, True)
        until("runner_x", lambda x: x <= 52)
        key(0x25, False)
        key(0x26, True)
        until("climbing", lambda n: n > 0)
        until("climbing", lambda n: n == 0)
        key(0x26, False)
        key(0x27, True)
        until("runner_x", lambda x: x >= 44)
        key(0x27, False)
        key(0x28, True)
        key(0xA5, True)
        symbols["upper_armor"] = symbols["armor"] + 1
        until("upper_armor", lambda hp: hp == 0)
        key(0xA5, False)
        key(0x28, False)
        arm(False)
        key(0x27, True)
        tap(0x09)
        until("climbing", lambda n: n == 1)
        run(8)
        capture("grab.png")
        key(0x26, True)
        until("climbing", lambda n: n == 0)
        key(0x26, False)
        until("scene", lambda s: s == 12, 250)
        key(0x27, False)
        rooms = "A1 D1 A2 C2 D2 E2 F2 A3 B3 C3 D3 E3 F3 A4 B4 C4 D4 E4 F4 A5 B5 C5 D5 BRIDGE".split()
        visited = set()

        def arrive(room):
            wait_room(rooms.index(room) + 11)
            assert memory(0x58000, 32768) == (BUILD / f"{room}.raw").read_bytes(), room
            visited.add(room)
            print(room, value("runner_x"), value("height"), value("health"), flush=True)

        def walk(x):
            if value("runner_x") == x:
                return
            room = value("scene")
            direction = 0x27 if value("runner_x") < x else 0x25
            key(direction, True)
            until("runner_x", lambda n: n == x, 480)
            key(direction, False)
            assert value("scene") == room and not value("death"), (room, x, value("health"))

        def cross(room, left=False):
            direction = 0x25 if left else 0x27
            key(direction, True)
            until("scene", lambda s: s == rooms.index(room) + 11, 550)
            key(direction, False)
            arrive(room)

        def use(x, target=None):
            walk(x)
            until("grounded", bool)
            run(10)
            assert any(memory(symbols["active"], 2)), ("no interaction", x, value("height"))
            key(0x0D, True)
            until("last_extra", lambda v: v == 4)
            key(0x0D, False)
            if target:
                arrive(target)
            until("last_extra", lambda v: v == 0, 500)

        def fight(slot=0, left=False):
            direction = 0x25 if left else 0x27
            arm(True)
            key(0x28, True)
            key(0xA5, True)
            key(direction, True)
            until("upper_armor" if slot else "armor", lambda n: n == 0, 480)
            until("plasma_y", lambda n: n == 0)
            key(direction, False)
            key(0xA5, False)
            key(0x28, False)
            arm(False)
            run(10)

        def drop(x, y):
            walk(x)
            key(0x28, True)
            key(0x09, True)
            until("grounded", lambda v: not v)
            key(0x09, False)
            key(0x28, False)
            until("grounded", bool)
            assert value("height") == y, (x, y, value("height"))

        def climb_to(x, y):
            walk(x)
            key(0x26, True)
            until("climbing", bool)
            start = value("game_updates_required")
            until("climbing", lambda n: not n)
            elapsed = (value("game_updates_required") - start) % 256
            assert 114 <= elapsed <= 132, (x, y, elapsed)
            key(0x26, False)
            assert value("height") == y, (x, y, value("height"))

        def acquired(index):
            assert memory(symbols["flag"] + index, 1) == b"\x01", index

        arrive("D1")
        capture("D1.png")
        key(0x25, True)
        until("scene", lambda s: s == 2)
        key(0x25, False)
        wait_room(2)
        cross("D1")
        assert memory(symbols["armor"], 2) == bytes([2, 2])
        fight()
        shields = value("health")
        key(0x25, True)
        until("scene", lambda s: s == 2)
        key(0x25, False)
        wait_room(2)
        assert memory(0x58000, 32768) == (BUILD / "ARENA.raw").read_bytes()
        assert value("runner_x") == 220 and value("height") == 174
        assert memory(symbols["armor"], 2) == bytes(2) and value("health") == shields
        cross("D1")
        assert memory(symbols["armor"], 2) == bytes([0, 2])
        assert value("health") == shields

        # Ordinary sustained input, not just a single step past the edge.
        key(0x27, True)
        until("height", lambda y: 92 < y < 130)
        assert 166 <= value("frames") <= 167
        capture("D1-fall.png")
        until("height", lambda y: y == 92)
        key(0x27, False)
        assert value("grounded") and value("runner_x") == 64
        climb_to(64, 174)

        def fall_right(edge, floor):
            walk(edge)
            assert value("grounded") and value("height") == floor + 82
            key(0x27, True)
            until("grounded", lambda n: not n)
            start = value("game_updates_required")
            key(0x27, False)
            assert value("runner_x") == edge + 4
            until("height", lambda y: floor < y < floor + 50)
            assert not value("climbing")
            until("grounded", bool)
            elapsed = (value("game_updates_required") - start) % 256
            assert 19 <= elapsed <= 25, elapsed
            print("One-storey fall: frames", elapsed)
            assert value("scene") == 12 and value("height") == floor

        fall_right(52, 92)
        climb_to(64, 174)
        assert value("runner_x") == 52
        walk(48)
        key(0x28, True)
        until("climbing", bool)
        key(0x28, False)
        run(16)
        assert value("climbing") == 1 and value("height") == 137
        capture("D1-hang.png")
        key(0x28, True)
        until("climbing", lambda n: not n)
        key(0x28, False)
        until("grounded", bool)
        assert value("height") == 92
        walk(100)
        run(12)
        capture("D1-middle.png")
        climb_to(132, 174)
        assert value("runner_x") == 152
        walk(144)
        until("grounded", bool)
        assert value("height") == 92
        fall_right(144, 10)
        fight(1)
        climb_to(144, 92)
        key(0x28, True)
        until("climbing", bool)
        until("grounded", bool)
        key(0x28, False)
        assert value("height") == 10
        walk(56)
        assert value("grounded")
        cross("D2", True)
        use(52)
        assert not memory(symbols["flag"] + 2, 1)[0], "door opened without a stone"
        cross("C2", True)
        use(196)
        acquired(1)
        key(0x49, True)
        until("item_index", lambda index: index == 1)
        key(0x49, False)
        cross("D2")
        use(52)
        acquired(2)
        drop(76, 92)
        fight(left=True)
        fight(1)
        use(84)
        acquired(3)
        drop(128, 10)
        use(128, "D3")
        drop(100, 92)
        drop(100, 10)
        fight()
        cross("E3")
        cross("F3")
        use(172)
        use(208)
        acquired(4)
        use(152)
        cross("E3", True)
        cross("D3", True)
        climb_to(120, 92)
        cross("C3", True)
        use(208)
        acquired(5)
        fight(left=True)
        walk(120)
        run(25)
        capture("C3.png")
        cross("B3", True)
        use(96, "BRIDGE")
        use(96)
        cross("A2", True)
        use(108)
        acquired(6)
        use(40)
        acquired(7)
        climb_to(40, 174)
        use(40, "A1")
        key(0xA5, True)
        key(0x27, True)
        until("sprite_index", lambda frame: 142 <= frame < 166)
        start_x = value("runner_x")
        run(40)
        sprint = value("runner_x") - start_x
        assert 36 <= sprint <= 44, sprint
        print("Running: pixels per 40 frames", sprint)
        key(0x27, False)
        key(0xA5, False)
        run(8)
        use(40, "A2")
        drop(128, 92)
        drop(128, 10)
        use(128, "A3")
        drop(124, 10)
        use(32)
        assert value("checkpoint")
        # Aim first, then roll across the seam and resume crouched fire.
        walk(224)
        arm(True)
        key(0x28, True)
        key(0xA5, True)
        until("pose", lambda p: p == 8)
        key(0x27, True)
        until("rolling", bool)
        until("scene", lambda s: s == rooms.index("B3") + 11)
        key(0x27, False)
        arrive("B3")
        until("pose", lambda p: p == 8)
        assert value("runner_x") == 20 and value("round_y") == 10
        key(0xA5, False)
        key(0x28, False)
        arm(False)
        walk(156)
        until("death", bool)
        until("scene", lambda s: s == 18, 300)
        arrive("A3")
        acquired(5)
        acquired(7)
        assert value("health") == 4
        cross("B3")
        climb_to(104, 92)
        cross("C3")
        cross("D3")
        drop(104, 10)
        cross("E3")
        climb_to(116, 92)
        climb_to(116, 174)
        fight()
        cross("F3")
        cross("E3", True)
        use(148, "E2")
        use(184)
        use(40)
        use(40)
        cross("F2")
        drop(40, 92)
        fight()
        drop(124, 10)
        walk(168)
        run(12)
        capture("F2.png")
        use(212)
        acquired(8)
        use(212)
        acquired(9)
        climb_to(124, 92)
        climb_to(40, 174)
        cross("E2", True)
        drop(128, 92)
        drop(128, 10)
        use(128, "E3")
        drop(148, 92)
        drop(148, 10)
        cross("D3", True)
        climb_to(120, 92)
        cross("C3", True)
        cross("B3", True)
        drop(112, 10)
        use(36, "B4")
        drop(80, 92)
        use(68)
        drop(104, 10)
        fight(left=True)
        fight(1)
        cross("C4")
        climb_to(44, 92)
        use(68)
        acquired(10)
        fight()
        cross("D4")
        drop(92, 10)
        fight()
        use(208)
        acquired(11)
        cross("E4")
        fight()
        use(100)
        use(172)
        acquired(12)
        acquired(13)
        cross("F4")
        fight()
        climb_to(160, 92)
        use(200)
        climb_to(200, 174)
        use(204)
        acquired(14)
        drop(204, 92)
        drop(204, 10)
        cross("E4", True)
        walk(140)
        key(0x28, True)
        cross("D4", True)
        key(0x28, False)
        climb_to(96, 92)
        cross("C4", True)
        drop(40, 10)
        cross("B4", True)
        climb_to(128, 92)
        climb_to(128, 174)
        cross("A4", True)
        use(164)
        acquired(15)
        drop(164, 92)
        fight(left=True)
        use(164)
        fight(1, left=True)
        use(72, "A5")
        drop(80, 92)
        use(68)
        acquired(17)
        drop(88, 10)
        cross("B5")
        shields = value("health")
        key(0x27, True)
        key(0x09, True)
        until("jump_mode", lambda mode: mode == 2)
        key(0x09, False)
        key(0x27, False)
        until("grounded", bool)
        assert value("health") == shields and 100 <= value("runner_x") <= 116
        climb_to(116, 92)
        cross("C5")
        capture("C5.png")
        use(48)
        acquired(16)
        assert not any(memory(symbols["flag"] + i, 1)[0] for i in (11, 13, 14))
        walk(80)
        key(0x27, True)
        key(0x09, True)
        until("grounded", lambda n: not n)
        key(0x09, False)
        until("grounded", bool)
        assert value("runner_x") >= 176 and value("height") == 92
        key(0x27, False)
        cross("D5")
        climb_to(112, 174)
        use(204)
        assert value("health") == 4
        walk(156)
        key(0x25, True)
        until("height", lambda y: y == 92)
        key(0x25, False)
        cross("C5", True)
        assert visited == set(rooms)
        key(0x25, True)
        until("pose", lambda n: n == 12)
        key(0x25, False)
        wait_room(3)
        assert not value("checkpoint") and not any(memory(symbols["flag"], 19))
        check_room("OPEN")
        check_assets()


check_running_jump()
with socket.socket() as reservation:
    reservation.bind(("127.0.0.1", 0))
    port = reservation.getsockname()[1]
with subprocess.Popen([
    EMULATOR, "--serve", "--tcp-port", str(port),
    "--boot-rom", TOOLS / "devector" / "boot" / "boots.bin",
    "--fdd", BUILD / "arcade.fdd", "--frame-mode", "borderless"
]) as emulator:
    try:
        for attempt in range(50):
            try:
                connection = socket.create_connection(("127.0.0.1", port), timeout=20)
                break
            except ConnectionRefusedError:
                if emulator.poll() is not None or attempt == 49:
                    raise
                time.sleep(0.05)
        with connection:
            check(connection)
    finally:
        emulator.terminate()
print("Boot, AY, both gap jumps, combat, checkpoint restore, all 26 rooms, belt and replay passed.")
