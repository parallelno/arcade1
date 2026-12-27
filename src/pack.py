"""Pack the editor sheets into stack streams for the 8080 compositor."""

import json
from pathlib import Path

import numpy as np
from assets import actor, mutant_poses, sheet as artwork, sprite

BUILD = Path("build")
# Keep the low video plane free for the progress bar during staged loads.
WINDOWS = [(3, 0x8000, 0x8000), (2, 0xA000, 0x6000),
           *((bank, 0x400, 0x6000) for bank in range(4))]
EXTRA = len(WINDOWS)
WINDOWS.extend((bank, 0x400, 0x6000) for bank in range(4))
WINDOWS.extend((bank, 0x8000, 0x6000) for bank in range(2))


def sheet(name):
    data = (BUILD / f"{name}.BIN").read_bytes()
    return np.frombuffer(data, np.uint8, count=len(data) // 1056 * 1056).reshape(-1, 4, 3, 44, 2)


def shifted(frame):
    bits = np.unpackbits(frame, axis=1)
    padded = np.zeros((4, 32, 44, 2), np.uint8)
    padded[:, :, :, 0] = 1
    padded[:, 2:26] = bits
    return np.packbits(padded, axis=1)


def encode(frame):
    x, y = np.nonzero(frame[0, :, :, 0] != 255)
    width = int(x.max()) + 1
    bottom = int(y.min())
    height = (int(y.max()) - bottom + 2) & ~1
    if bottom + height > 44:
        bottom -= 1
    stream = bytearray()
    for plane in frame:
        for column in plane[:width]:
            column = column[bottom:bottom + height]
            rows = np.flatnonzero(column[:, 0] != 255)
            if not rows.size:
                stream.extend((128, 44 * 3))  # Jump past the opaque tail.
                continue
            start, end = int(rows[0]), int(rows[-1]) + 1
            if not column[start:end, 0].any():
                stream.extend((128 + start, (44 - end + start) * 3))
            else:
                # Two rows minimum keeps the masked entry offset in one byte.
                start = min(start, height - 2)
                end = max(end, start + 2)
                stream.extend((start, (44 - end + start) * 6))
            stream.extend(column[start:end].tobytes())
    return width, height, bottom, stream


def motion(frames):
    hero = artwork("Playable Characters")
    header = []
    raw = bytearray()

    def append(data, smooth=False, half_step=None):
        variants = np.frombuffer(data, np.uint8).reshape(-1, 4, 3, 44, 2)
        if smooth:
            between = variants if half_step is None else np.frombuffer(half_step, np.uint8).reshape(variants.shape)
            variants = [*variants, *map(shifted, between)]
        for frame in variants:
            frames.append(frame)
            padded = np.zeros((4, 4, 44, 2), np.uint8)
            padded[:, :, :, 0] = 255
            padded[:, :frame.shape[1]] = frame
            raw.extend(padded.tobytes())

    def pose(row, col):
        pixels = hero[row*48:(row+1)*48, col*32:(col+1)*32]
        return actor(pixels, (pixels[:, :, 0] != 247) & pixels.any(axis=2))

    def clip(name, row, columns, smooth=False):
        header.append(f"#define {name} {len(frames)}")
        for col in columns:
            append(sprite(pose(row, col)[:, ::-1]), smooth)

    clip("WALK_BETWEEN", 1, [3, 5, 8, 10], True)
    clip("RUN_BETWEEN", 4, [5, 7, 9, 11, 13, 15], True)
    clip("AIRBORNE", 12, [8, 10, 12, 14], False)
    clip("PULL_STAND", 26, [4, 2])
    direct_end = len(frames)
    header.append(f"#define GUN_WALK {len(frames)}")
    # The first half of each step always uses the 2/6 px shifts, so it
    # can carry a distinct whole-body pose without another set of slots.
    for first, last in ((1, 3), (5, 7), (8, 10), (12, 14)):
        append(sprite(pose(19, last)[:, ::-1]), True, sprite(pose(19, first)[:, ::-1]))
    clip("DRAW_GUN", 24, [12, 15])
    clip("TOUCHDOWN", 17, [5, 10], False)
    clip("ROLL_BETWEEN", 15, [6, 9, 11, 13])
    clip("PULL_BETWEEN", 44, [3, 2])
    clip("PULL_PLANT", 26, [7])
    header.append(f"#define DEPLOYING {len(frames)}")
    robot = artwork("Enemies - Small Robot")
    for left in (88, 210):
        pixels = robot[29:58, left:left+20]
        append(sprite(actor(pixels, (pixels != robot[0, 0]).any(axis=2)), False))
    clip("GUN_LOW", 20, [6])
    clip("BEND", 17, [1])
    clip("GUN_BEND", 20, [3])
    header.append(f"#define MUTANT_POSES {len(frames)}")
    for cell in mutant_poses()[1:]:
        append(sprite(cell))
    (BUILD / "motion.h").write_text("\n".join(header) + "\n", encoding="ascii")
    (BUILD / "MOTION.raw").write_bytes(raw)
    return direct_end


def pack():
    poses, actions = sheet("POSES"), sheet("ACTIONS")
    frames = [*poses[:28], *actions[:28], *sheet("EFFECTS"), *poses[28:],
              *actions[28:], *sheet("ROLL"), *sheet("WORLD"), *sheet("RUN")]
    mapping = json.loads(Path("src/animation.json").read_text())["frames"]
    # Additional 2/6 pixel variants follow the editor's logical walk/run slots.
    for slot in [*range(4, 20, 2), *range(142, 166, 2)]:
        source = mapping.get(str(slot), slot)
        frames.extend(shifted(frames[source + i]) for i in (0, 1))

    direct_end = motion(frames)
    banks = [bytearray() for _ in WINDOWS]
    encoded = [encode(frame) for frame in frames]
    offsets = [frame[2] for frame in encoded]
    table = [""] * len(frames)
    # Place large streams first, but keep the lookup table in logical slot order.
    for index in sorted(range(len(encoded)), key=lambda i: len(encoded[i][3]), reverse=True):
        width, height, _, stream = encoded[index]
        # Prefer the directly drawable disk for the most frequent strides.
        direct = index < 28 or 56 <= index < 70 or 86 <= index < 88 or 110 <= index < direct_end
        candidates = range(EXTRA) if direct else range(EXTRA, len(banks))
        i = max(candidates, key=lambda j: WINDOWS[j][2] - len(banks[j]))
        bank, base, capacity = WINDOWS[i]
        address = base + len(banks[i])
        if i >= EXTRA:
            blocks = (len(stream) + 31) // 32
            if blocks > 64:
                raise ValueError(f"Frame {index} exceeds the dialogue scratch buffer")
            banks[i].extend((blocks, 0))
            stream.extend(bytes(32 * blocks - len(stream)))
        banks[i].extend(stream)
        if len(banks[i]) > capacity:
            raise ValueError(f"ACT{i} exceeds its RAM-disk window")
        mode = f"RAM_DISK_S{bank}" + (" | WORK" if i < EXTRA else "")
        # Share the last byte with the compositor: 1-4 columns, up to 44 rows.
        size = ((width - 1) << 6) | height
        table[index] = f"    .word {address}\n    .byte {mode}, {size}"
    # Resolve remaps in the existing metadata without a separate 170-byte RAM table.
    slots = list(range(len(frames)))
    for slot, source in mapping.items():
        slots[int(slot):int(slot)+2] = [source, source + 1]
    offsets = [offsets[i] for i in slots]
    table = [table[i] for i in slots]
    palette = (BUILD / "POSES.BIN").read_bytes()[-16:]
    for i, data in enumerate(banks):
        (BUILD / f"ACT{i}.BIN").write_bytes(data)
    code = ["game_colors: .byte " + ", ".join(map(str, palette)),
            "sprite_bottom: .byte " + ", ".join(map(str, offsets)), "sprite_table:", *table]
    (BUILD / "sprites.asm").write_text("\n".join(code) + "\n", encoding="ascii")


if __name__ == "__main__":
    pack()
