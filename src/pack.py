"""Pack the editor sheets into stack streams for the 8080 compositor."""

import json
from pathlib import Path

import numpy as np

BUILD = Path("build")
# Keep the low video plane free for the progress bar during staged loads.
WINDOWS = [(3, 0x8000, 0x8000), (2, 0xA000, 0x6000),
           *((bank, 0x400, 0x6000) for bank in range(4))]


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


def pack():
    poses, actions = sheet("POSES"), sheet("ACTIONS")
    frames = [*poses[:28], *actions[:28], *sheet("EFFECTS"), *poses[28:],
              *actions[28:], *sheet("ROLL"), *sheet("WORLD"), *sheet("RUN")]
    mapping = json.loads(Path("src/animation.json").read_text())["frames"]
    # Additional 2/6 pixel variants follow the editor's logical walk/run slots.
    for slot in [*range(4, 20, 2), *range(142, 166, 2)]:
        source = mapping.get(str(slot), slot)
        frames.extend(shifted(frames[source + i]) for i in (0, 1))

    banks = [bytearray() for _ in WINDOWS]
    sizes, table, offsets = ["sprite_sizes:"], ["sprite_table:"], []
    for frame in frames:
        width, height, bottom, stream = encode(frame)
        offsets.append(bottom)
        i = min(range(len(banks)), key=lambda j: len(banks[j]) / WINDOWS[j][2])
        bank, base, capacity = WINDOWS[i]
        address = base + len(banks[i])
        banks[i].extend(stream)
        if len(banks[i]) > capacity:
            raise ValueError(f"ACT{i} exceeds its RAM-disk window")
        sizes.append(f"    .byte {height}, {width}")
        table.extend([f"    .word {address}", f"    .byte RAM_DISK_S{bank} | WORK, {width}"])
    palette = (BUILD / "POSES.BIN").read_bytes()[-16:]
    for i, data in enumerate(banks):
        (BUILD / f"ACT{i}.BIN").write_bytes(data)
    code = ["game_colors: .byte " + ", ".join(map(str, palette)),
            "sprite_bottom: .byte " + ", ".join(map(str, offsets)), *sizes, *table]
    (BUILD / "sprites.asm").write_text("\n".join(code) + "\n", encoding="ascii")


if __name__ == "__main__":
    pack()
