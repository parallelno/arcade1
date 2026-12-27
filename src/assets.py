"""Convert the supplied map, sprite sheets and recording to v6gel resources."""

import struct
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build"
REF = ROOT / "ref"
TOOLS = ROOT / "tools" / "local"
VIDEO = REF / "gameplay01.mp4"
GAMEPLAY = REF / "The Quest for Identity - gameplay.mp4"
MOTION = REF / "The Quest for Identity - jump and fall.mp4"
ZX0 = TOOLS / "zx0" / "salvador.exe"
FFMPEG = TOOLS / "ffmpeg" / "ffmpeg.exe"
PALETTE = np.array([
    (0, 0, 0), (0, 1, 0), (1, 2, 0), (2, 3, 0),
    (3, 4, 1), (5, 5, 1), (6, 6, 2), (7, 7, 3),
    (1, 2, 1), (1, 3, 1), (2, 4, 2), (3, 5, 3),
    (3, 1, 0), (6, 3, 1), (2, 1, 2), (4, 3, 3),
])
RGB = PALETTE * 255 // [7, 7, 3]


def extract(second, *args, video=VIDEO):
    return subprocess.check_output([
        FFMPEG, "-v", "error", "-ss", str(second), "-i", video, *args, "-"
    ])


def frame(second):
    data = extract(second, "-vf", "scale=256:192", "-frames:v", "1",
                   "-pix_fmt", "rgb24", "-f", "rawvideo")
    return np.frombuffer(data, np.uint8).reshape(192, 256, 3).copy()


def indexed(pixels, height):
    image = Image.fromarray(pixels).resize((pixels.shape[1], height), Image.Resampling.NEAREST)
    distance = np.asarray(image)[:, :, None, :] - RGB
    return (distance ** 2).sum(axis=3).argmin(axis=2).astype(np.uint8)


def planes(image):
    # Each byte column runs from the bottom of the screen to the top.
    return np.stack([np.packbits((image[::-1] >> n) & 1, axis=1).T for n in (3, 2, 1, 0)])


def message(second):
    # The text and portrait are already present in the recording. Sample
    # near the centers of source pixels to retain the thin glyph strokes.
    raw = extract(second, "-vf", "scale=256:192:flags=neighbor", "-frames:v", "1",
                  "-pix_fmt", "rgb24", "-f", "rawvideo")
    rgb = np.frombuffer(raw, np.uint8).reshape(192, 256, 3)
    red, green, _ = rgb.transpose(2, 0, 1)
    indices = np.select([red > 165, red > 85, green > 175, green > 90, green > 35],
                        [7, 6, 5, 4, 2], default=0).astype(np.uint8)
    return np.asarray(Image.fromarray(indices).resize((256, 256), Image.Resampling.NEAREST))


def scene(name, pixels):
    raw = OUT / f"{name}.raw"
    raw.write_bytes(planes(pixels).tobytes())
    with TemporaryDirectory() as folder:
        packed = Path(folder) / name
        source = raw
        tail = b""
        if name == "CUBE":
            # Allow a 1 KiB gap between the ends of the output and in-place
            # ZX0 stream. The loader saves the raw tail before decoding.
            source = Path(folder) / "prefix"
            pixels = raw.read_bytes()
            source.write_bytes(pixels[:-1024])
            tail = pixels[-1024:]
        subprocess.run([ZX0, "-classic", "-c", source, packed], check=True, stdout=subprocess.DEVNULL)
        data = tail + packed.read_bytes()
        if len(data) > 32768:
            raise ValueError(f"{name} exceeds scene buffer")
        (OUT / f"{name}.BIN").write_bytes(data + bytes(len(data) % 2))


def armed_pose():
    rows = [
        "      cc", "     cccc", "     cccd", "     ccdd",
        "     cddd     444444", "     ccdd     d4444", "    4ccd44444ddd",
        "    444444444dd", "   44cc4cccccc", "   4ccc4cc",
        "   4cccdcc", "   4ccddcc", "   4ccddcc", "   4cccddc",
        "   4ccccdc", "   4cccccc", "   4ccccce", "    cceeea",
        "    cceeaf", "    ceeafff", "     eeafff",
        "    eeeaffff", "    eeaaffff", "    eea  ffff", "   aee   ffff",
        "   aee    fff", "   ae     fff", "  aee     fff", "  ae      fff",
        "  ae      fff", " ae       fff", " ae       fff", " ae       fff",
        " ae       fff", " ae       fff", "ae        fff", "ae        fff",
        "ae        fff", "a         4666", "46        66666",
    ]
    ink = np.full((44, 20), 16, np.uint8)
    for y, row in enumerate(rows, 4):
        ink[y, :len(row)] = ["0123456789abcdef ".index(c) for c in row]
    return ink


def sprite(image, mirrored=True):
    result = bytearray()
    for step in ((1, -1) if mirrored else (1,)):
        for shift in (0, 4):
            ink = np.pad(image[:, ::step], ((0, 0), (shift, 4 - shift)), constant_values=16)
            data = planes(ink & 15)
            keep = planes((ink == 16).astype(np.uint8) * 15)
            result.extend(np.stack((keep, data), axis=-1).tobytes())
    return result


def sheet(name):
    with Image.open(REF / f"The Quest for Identity - {name}.png") as source:
        return np.array(source.convert("RGB"))


def actor(pixels, mask):
    y, x = np.nonzero(mask)
    rect = np.s_[y.min():y.max()+1, x.min():x.max()+1]
    ink = np.where(mask[rect], indexed(pixels[rect], np.ptp(y) + 1), 16).astype(np.uint8)
    h, w = ink.shape
    size = min(20, w), min(44, round(h * 256 / 224))
    out = np.full((44, 20), 16, dtype=np.uint8)
    left = (20 - size[0]) // 2
    out[-size[1]:, left:left+size[0]] = Image.fromarray(ink).resize(size, Image.Resampling.NEAREST)
    return out


def mutant_poses():
    with Image.open(ROOT / "src" / "mutant.png") as source:
        if source.mode != "P" or source.size != (80, 176) or source.info.get("transparency") != 16:
            raise ValueError("Expected 4x4 indexed mutant cells with transparent index 16")
        return np.array(source).reshape(4, 44, 4, 20).transpose(0, 2, 1, 3).reshape(16, 44, 20)


def graphics():
    jungle = sheet("Levels - Stage 01_ Titan Jungle")
    font = sheet("Miscellaneous - Font")

    def recorded(second, video=GAMEPLAY):
        data = extract(second, "-vf", "scale=256:192:flags=neighbor", "-frames:v", "1",
                       "-pix_fmt", "rgb24", "-f", "rawvideo", video=video)
        return np.frombuffer(data, np.uint8).reshape(192, 256, 3)

    rooms = []
    for row, columns in enumerate(("AD", "ACDEF", "ABCDEF", "ABCDEF", "ABCD")):
        for column in columns:
            x, y = (ord(column) - 65) * 256, row * 224
            name = f"{column}{row + 1}"
            scene(name, indexed(jungle[y:y+224, x:x+256], 256))
            rooms.append(name)

    # The FDD descriptors follow WATCH; the code and font follow the descriptors.
    with (OUT / "world.asm").open("w") as assembly:
        for name in rooms:
            length = (OUT / f"{name}.BIN").stat().st_size
            print(f" FDD_LOAD_PARAMS(file_{name}, RAM_DISK_OFF_CMD, scene_buffer, {length})", file=assembly)
        print(" FDD_LOAD_PARAMS(bridge_name, RAM_DISK_OFF_CMD, scene_buffer, BRIDGE_LEN)", file=assembly)
        for name in rooms:
            print(f'file_{name}: .text "{name:<8}BIN"', file=assembly)
        print("letters:", file=assembly)
        for code in range(32, 91):
            row, col = divmod(code - 64, 16)
            y, x = 40 + row * 8, 8 + col * 8
            glyph = font[y:y+8, x:x+8, 0] == 248
            if code == 32:
                glyph[:] = False
            print(" .byte " + ",".join(map(str, np.packbits(glyph, axis=1).ravel())), file=assembly)

    # Foreground objects use the recording's native 256 x 192 coordinates.
    def prop(second, x, y, w, h, mask, icon=False):
        patch = recorded(second)[y:y+h, x:x+w]
        if icon:
            patch = np.asarray(Image.fromarray(patch).resize((18, 9), Image.Resampling.NEAREST))
        r, g, b = patch.astype(int).transpose(2, 0, 1)
        return actor(patch, mask(r, g, b))

    def person(r, g, b):
        return (r > g + 12) | (b > g + 45) | (r + g + b < 88)

    def metal(r, g, b):
        return (b > g + 8) | (r > g + 12) | (b > 140) | (r + g + b < 90)

    mutant = mutant_poses()[0]
    props = [
        mutant, mutant[:, ::-1], prop(336, 43, 94, 19, 29, person),
        prop(198, 214, 166, 23, 18, person),
        prop(150, 48, 108, 23, 17, lambda r, g, b: b > 40),
        prop(67.5, 104, 144, 16, 14, lambda r, g, b: r > 75),
        prop(76, 118, 96, 65, 36, lambda r, g, b: (b > g + 30) | (r > g) | (g < 24), True),
        prop(128, 62, 5, 18, 13, metal),
        prop(208, 131, 85, 106, 59, lambda r, g, b: (g >= b) | (g > 45), True),
        prop(259, 116, 96, 62, 36, lambda r, g, b: (b > r + 20) | (g > r + 35), True),
        prop(262, 41, 79, 17, 12, metal),
        prop(91, 122, 168, 16, 16, lambda r, g, b: g > r + 75),
        prop(128, 83, 121, 20, 5, lambda r, g, b: g > 150),
        prop(212, 117, 98, 66, 33, lambda r, g, b: (r > 115) & (b > 50), True),
        prop(256, 211, 176, 20, 9, lambda r, g, b: r > g + 6),
    ]
    (OUT / "WORLD.BIN").write_bytes(b"".join(sprite(item, False) for item in props))

    for name, x, y in (("BRIDGE", 256, 224), ("LEDGE", 256, 0), ("ARENA", 512, 0)):
        room = indexed(jungle[y:y+224, x:x+256], 256)
        scene(name, room)
        if name == "LEDGE":
            title = recorded(6)
            room[8:30, 232:248] = indexed(title[6:22, 232:248], 22)
            scene("OPEN", room)

    hero = sheet("Playable Characters")
    robot = sheet("Enemies - Small Robot")

    def pose(row, col):
        pixels = hero[row:row+48, col*32:col*32+32]
        return actor(pixels, (pixels[:, :, 0] != 247) & pixels.any(axis=2))

    def bot(left, top, right, bottom):
        pixels = robot[top:bottom, left:right]
        return actor(pixels, (pixels != robot[0, 0]).any(axis=2))

    rolls = [pose(720, col)[:, ::-1] for col in (5, 8, 10, 12, 14)]
    run = b"".join(sprite(pose(192, col)[:, ::-1]) for col in (4, 6, 8, 10, 12, 14))
    # D1: arms raised as the runner drops past the branch onto the middle shelf.
    crop = np.s_[53:90, 62:79]
    falling = recorded(58.034)[crop]
    mask = np.abs(falling.astype(int) - recorded(58.4)[crop]).max(axis=2) > 35
    (OUT / "RUN.BIN").write_bytes(run + sprite(actor(falling, mask)))
    cube = np.full((44, 20), 16, dtype=np.uint8)
    cube[-7:, 4:14] = indexed(recorded(11)[56:61, 36:46], 7)
    (OUT / "ROLL.BIN").write_bytes(b"".join(sprite(roll) for roll in rolls) + sprite(cube, False))

    # Keep video backgrounds for subtraction only.
    bridge = frame(74)
    bridge[:62, 31:52] = frame(75.6)[:62, 31:52]
    ledge = frame(82)
    ledge[150:, 236:] = frame(79.1)[150:, 236:]
    arena = frame(104)
    arena[:80, 218:] = frame(90)[:80, 218:]
    pickup = indexed(frame(14.7), 256)
    background = indexed(jungle[224:448, 256:512], 256)
    pickup[24:36, 46:114] = background[24:36, 46:114]
    for i, letter in enumerate("HOLOCUBE"):
        row, col = divmod(ord(letter) - ord("A") + 1, 16)
        y, x = 40 + 8 * row, 8 + 8 * col
        glyph = font[y:y+8, x:x+8, 0]
        left = 48 + i * 8
        label = pickup[26:34, left:left+8]
        label[glyph != font[0, 0, 0]] = 0
        label[glyph == 248] = 13
    scene("CUBE", pickup)
    pages = [("REPLAY", 42), ("HELLO", 46.5), ("CONRAD", 50),
             ("TIME", 55), ("IAN", 62), ("WATCH", 69)]
    for name, second in pages:
        scene(name, message(second))
        if (OUT / f"{name}.BIN").stat().st_size > 2048:
            raise ValueError(f"{name} exceeds dialogue buffer")

    def cut(room, time, center, bottom, top_trim=0, radius=10, rows=33):
        crop = np.s_[bottom - rows:bottom, center - radius:center + radius]
        pixels = frame(time)[crop]
        diff = np.abs(pixels.astype(int) - room[crop]).max(axis=2)
        visible = np.asarray(Image.fromarray(diff > 35).resize((2 * radius, 44), Image.Resampling.NEAREST))
        ink = np.where(visible, indexed(pixels, 44), 16).astype(np.uint8)
        ink[:top_trim] = 16
        if radius != 10:
            ink = np.asarray(Image.fromarray(ink).resize((20, 44), Image.Resampling.NEAREST))
        return ink

    # At frame 107 the runner has walked clear of the jump location.
    jump_crop = np.s_[120:185, 64:84]
    empty = recorded(107 / 30, MOTION)[jump_crop]

    def jump_pose(number):
        pixels = recorded(number / 30, MOTION)[jump_crop]
        mask = np.abs(pixels.astype(int) - empty).max(axis=2) > 40
        return actor(pixels, mask)

    # Seven poses per half-bank, four variants per pose (direction and shift).
    sprites = bytearray()
    for row, col in [(0, 1), (48, 2), (48, 4), (48, 7), (48, 9)]:
        sprites.extend(sprite(pose(row, col)[:, ::-1]))
    sprites.extend(sprite(jump_pose(383)))
    sprites.extend(sprite(pose(46*48, 1)[:, ::-1]))
    gap_reach = cut(arena, 100.25, 98, 56, radius=16)
    sprites.extend(sprite(gap_reach, False))
    palette = (PALETTE @ [1, 8, 64]).astype(np.uint8).tobytes()
    (OUT / "POSES.BIN").write_bytes(sprites + palette)
    actions = [
        armed_pose(), pose(21*48, 6)[:, ::-1],
        pose(1200, 4),
        pose(25*48, 3)[:, ::-1],
        pose(25*48, 2)[:, ::-1],
        cut(arena, 88.67, 66, 185), jump_pose(401),
    ]
    climbing = b"".join(sprite(pose) for pose in actions)
    (OUT / "ACTIONS.BIN").write_bytes(climbing + sprite(gap_reach[:, ::-1], False))

    effects = [
        bot(9, 8, 27, 25), bot(6, 60, 26, 86),
        bot(71, 96, 104, 120), bot(109, 93, 143, 120),
    ]
    shots = frame(86.05)
    for left, right in [(42, 52), (72, 80)]:
        ink = np.full((44, 20), 16, dtype=np.uint8)
        patch = shots[164:171, left:right]
        diff = np.abs(patch.astype(int) - arena[164:171, left:right]).max(axis=2)
        start = (20 - patch.shape[1]) // 2
        ink[18:25, start:start + patch.shape[1]] = np.where(diff > 36, indexed(patch, 7), 16)
        effects.append(ink)
    effects.append(cut(arena, 84.65, 22, 185))
    effects.append(cut(ledge, 4.2, 87, 61))
    effects.extend([
        cut(ledge, 5.2, 89, 101, rows=41),
        cut(ledge, 6.12, 92, 106),
        cut(ledge, 6.5, 110, 155, radius=14),
        cut(ledge, 6.85, 90, 157, radius=15),
        cut(ledge, 7.1, 103, 163, rows=40),
        cut(ledge, 7.45, 105, 185),
        cut(bridge, 76.18, 74, 52, rows=40),
    ])
    (OUT / "EFFECTS.BIN").write_bytes(b"".join(sprite(pose, False) for pose in effects))


def audio(second, duration):
    raw = extract(second, "-t", str(duration), "-ac", "1", "-ar", "8000", "-f", "f32le")
    return np.frombuffer(raw, "<f4")


def sound_effects():
    lines = []
    for name, second, frames in [("shot", 86.02, 7), ("hit", 85.72, 7),
                                 ("blast", 87.66, 19)]:
        samples = audio(second, frames / 50).reshape(frames, 160)
        levels = np.abs(np.fft.rfft(samples * np.hanning(160), 800, axis=1))
        tones = []
        for level in levels:
            peak = level[10:250].argmax() + 10
            level[max(0, peak - 10):peak + 11] = 0
            other = level[10:250].argmax() + 10
            tones.extend([round(150000 / peak), round(150000 / other)])
        lines.append(f"{name}_cue: .word " + ", ".join(map(str, tones)) + ", 0")
    (OUT / "sfx.asm").write_text("\n".join(lines) + "\n", encoding="ascii")


def music():
    # Follow persistent partials of the recorded Holocube audio, not the
    # loudest bin of each 20 ms frame (which follows clicks and effects).
    samples = audio(46.0, 25.6).reshape(128, 1600)
    level = np.abs(np.fft.rfft(samples * np.hanning(1600), 8000, axis=1))
    steady = np.minimum(level, np.maximum(np.roll(level, 1, 0), np.roll(level, -1, 0)))
    regs = np.zeros((14, 1280), dtype=np.uint8)
    regs[7] = 0x38
    regs[13] = 255
    for channel, (lo, hi) in enumerate(((65, 155), (155, 390), (390, 880))):
        previous = None
        for i, spectrum in enumerate(steady):
            peak = lo + spectrum[lo:hi].argmax()
            if previous is not None and (abs(previous - peak) < 5 or
                                         spectrum[previous] > spectrum[peak] * .55):
                peak = previous
            period = round(1750000 / (16 * peak))
            sl = slice(i * 10, i * 10 + 10)
            regs[channel * 2, sl] = period & 255
            regs[channel * 2 + 1, sl] = period >> 8
            volume = int(np.clip(2 * np.log2(spectrum[peak] + .01) + 1, 0, 10 - channel))
            regs[8 + channel, sl] = volume
            if peak != previous:
                regs[8 + channel, i * 10] = volume // 2
                if i:
                    regs[8 + channel, i * 10 - 1] //= 2
            previous = peak
    regs[8:11, -16:] = 0
    # v6gel GC tasks occupy $8000..$8edf; pointers precede the 14 streams.
    (OUT / "MUSIC.raw").write_bytes(regs.tobytes())
    payload = bytearray(0xEE0 + 28)
    with TemporaryDirectory() as folder:
        for reg, stream in enumerate(regs):
            raw = Path(folder) / str(reg)
            packed = raw.with_suffix(".zx0")
            raw.write_bytes(stream.tobytes())
            subprocess.run([ZX0, "-classic", "-w", "256", raw, packed],
                           check=True, stdout=subprocess.DEVNULL)
            struct.pack_into("<H", payload, 0xEE0 + reg * 2, 0x8000 + len(payload))
            payload.extend(packed.read_bytes())
    if len(payload) > 32768:
        raise ValueError("Music exceeds RAM-disk bank 2")
    return payload[0xEE0:] + bytes(len(payload) % 2)


if __name__ == "__main__":
    graphics()
    sound_effects()
    (OUT / "MUSIC.BIN").write_bytes(music())
