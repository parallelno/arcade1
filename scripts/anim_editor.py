"""Inspect and tune the animation slots used by the 8080 game."""
import re
from itertools import accumulate

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QCheckBox, QComboBox, QHBoxLayout, QLabel, QPushButton,
                               QSlider, QWidget)

from editor import Editor, choice, launch, motion_sprite, spin, sprite
from project import ARRAYS, BUILD, FORWARD_RISE, ICONS, LIMITS, animation_header, motion_ticks, pull_depths
from project import MUTANT_IDLE, mutant_attack

MOTION = {name: int(base) for name, base in re.findall(
    r"#define (\w+) (\d+)", (BUILD / "motion.h").read_text())}

def mutant_slot(cell):
    return MOTION["MUTANT_POSES"] + (cell - 1) * 4 if cell else 112


CLIPS = {
    "Runner": {
        "Walk": ([4, 8, 12, 16], "walk_ticks"),
        "Run": (list(range(142, 166, 4)), "run_rate run_ticks"),
        "Running leap": ([MOTION["AIRBORNE"], MOTION["TOUCHDOWN"]], "leap_ticks leap_arc leap_distance"),
        "Gun walk": ([MOTION["GUN_WALK"] + i * 8 for i in range(4)], "walk_ticks"),
        "Crouch": ([MOTION["BEND"], 24], ""),
        "Gun crouch": ([MOTION["GUN_BEND"], MOTION["GUN_LOW"]], ""),
        "Draw gun": ([MOTION["DRAW_GUN"], MOTION["DRAW_GUN"] + 4, 28], ""),
        "Standing jump": ([52, MOTION["BEND"], 20, 52], "jump_prepare jump_ticks jump_arc landing_ticks"),
        "Forward jump": ([52, MOTION["BEND"], MOTION["AIRBORNE"], MOTION["TOUCHDOWN"]], "jump_prepare"),
        "Fall": ([166, 52], "fall_ticks"),
        "Pull up": ([36, 40, 44, MOTION["PULL_BETWEEN"], MOTION["PULL_BETWEEN"] + 4,
                     MOTION["PULL_PLANT"], MOTION["PULL_STAND"], MOTION["PULL_STAND"] + 4, 0], "pull_times"),
        "Opening descent": ([70, 72, 74, 74, 76, 78, 80, 82], "drop_times"),
        "Roll": ([90, 94, 98, 102, 106], "roll_ticks"),
        "Aim": ([28, 0], "fire_delay"),
        "Crouch fire": ([32, MOTION["GUN_LOW"]], "fire_delay"),
        "Idle": ([0], ""), "Bridge reach": ([84], ""), "Hurt": ([68], ""),
        "Gap catch": ([86, 36], ""), "Landing": ([52, 0], "landing_ticks"),
    },
    "Stunbot": {"Deploy": ([56, 58], "deploy_ticks patrol_ticks"), "Burst": ([60, 62], "blast_ticks")},
    "Mutant": {"Rest": ([mutant_slot(i) for i in MUTANT_IDLE], ""),
               "Attack": ([mutant_slot(4)], "deploy_ticks"),
               "Death": ([mutant_slot(i) for i in range(12, 16)], "")},
    "Projectiles": {"Shot": ([64], "shot_speed"), "Plasma": ([66], "plasma_speed")},
    "World": {name.title(): ([index], "") for name, index in ICONS.items() if name != "MUTANT"}
             | {"Holocube": ([110], "")},
}
NOTES = {
    "walk_ticks": "Walk step ticks", "run_rate": "Run rate (×4 px/s)",
    "leap_ticks": "Ticks per sample",
    "jump_prepare": "Wind-up ticks", "jump_ticks": "Ticks per sample",
    "landing_ticks": "Idle recovery ticks",
    "fall_ticks": "Fall sample ticks", "roll_ticks": "Pose hold (3 ticks/unit)",
    "run_ticks": "Ticks per pose",
    "hit_radius": "Contact radius (px)", "shot_speed": "Shot px/update",
    "plasma_speed": "Plasma px/update", "fire_delay": "Fire delay (updates)",
    "deploy_ticks": "Arm open (updates)", "blast_ticks": "Burst (updates)",
    "patrol_ticks": "Patrol (updates)",
}


class Preview(QWidget):
    def __init__(self, editor):
        super().__init__()
        self.editor = editor
        self.setMinimumHeight(320)

    def paintEvent(self, event):
        e = self.editor
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#0f1821"))
        scale = max(1, min(self.width() // 160, self.height() // 144))
        p.translate(self.width() // 2, self.height() // 2)
        p.scale(scale, scale)
        p.setPen(QPen(QColor("#213443"), 0))
        for i in range(-144, 145, 8):
            p.drawLine(i, -120, i, 120)
            p.drawLine(-144, i, 144, i)
        baseline = 10 if e.name_clip in ("Fall", "Pull up", "Opening descent") else 26
        p.setPen(QPen(QColor("#598094"), 0))
        p.drawLine(-144, baseline, 144, baseline)
        t = e.slider.value()
        slot, dx, dy = e.sample(t)
        x, y = dx - 10, baseline - dy
        base = MOTION["WALK_BETWEEN"]
        img = motion_sprite(slot - base) if slot >= base else sprite(e.mapped(slot))
        p.drawImage(x, y - 44, img)
        if e.bounds.isChecked():
            p.setPen(QPen(QColor("#73ddc1"), 0))
            p.drawRect(x, y - 44, 24, 44)
            r = e.data["hit_radius"]
            p.setPen(QPen(QColor("#ffc364"), 0, Qt.DashLine))
            p.drawRect(x - r, y - r, r * 2, r * 2)
        p.end()


class AnimationEditor(Editor):
    def __init__(self):
        super().__init__("Animation editor", "animation", animation_header)
        bar = QHBoxLayout()
        self.left.addLayout(bar)
        self.entity = QComboBox()
        self.entity.addItems(CLIPS)
        self.clip = QComboBox()
        bar.addWidget(self.entity)
        bar.addWidget(self.clip, 1)
        self.canvas = Preview(self)
        self.left.addWidget(self.canvas, 1)
        self.info = QLabel()
        self.left.addWidget(self.info)
        self.slider = QSlider(Qt.Horizontal)
        self.left.addWidget(self.slider)
        controls = QHBoxLayout()
        self.left.addLayout(controls)
        self.play = QPushButton("Play")
        self.play.setCheckable(True)
        self.play.setShortcut("Space")
        self.timer = QTimer(self)
        self.timer.setInterval(20)
        self.timer.timeout.connect(self.next_frame)
        self.play.toggled.connect(self.playback)
        controls.addWidget(self.play)
        for title, direction in [("−1", -1), ("+1", 1)]:
            button = QPushButton(title)
            button.clicked.connect(lambda _, d=direction: self.scrub(d))
            controls.addWidget(button)
        self.bounds = QCheckBox("Bounds")
        self.bounds.setChecked(True)
        self.bounds.toggled.connect(self.canvas.update)
        controls.addWidget(self.bounds)
        controls.addWidget(choice(["0.25×", "0.5×", "1×", "2×"], "1×",
                                  lambda s: self.timer.setInterval(round(20 / float(s[:-1])))))
        self.slider.valueChanged.connect(self.refresh)
        self.entity.currentTextChanged.connect(self.select_entity)
        self.clip.currentTextChanged.connect(self.select_clip)
        self.select_entity()

    def playback(self, enabled):
        self.play.setText("Pause" if enabled else "Play")
        if enabled:
            self.timer.start()
        else:
            self.timer.stop()

    def next_frame(self):
        self.slider.setValue((self.slider.value() + 1) % (self.slider.maximum() + 1))

    def scrub(self, step):
        self.play.setChecked(False)
        self.slider.setValue(self.slider.value() + step)

    def select_entity(self):
        self.clip.blockSignals(True)
        self.clip.clear()
        self.clip.addItems(CLIPS[self.entity.currentText()])
        self.clip.blockSignals(False)
        self.select_clip()

    def mapped(self, slot):
        return self.data["frames"].get(str(slot), slot)

    def select_clip(self):
        self.name_clip = self.clip.currentText()
        self.slots, fields = CLIPS[self.entity.currentText()][self.name_clip]
        form = self.new_form(self.name_clip + "  /  game settings")
        for key in fields.split() + ["hit_radius"]:
            if key in ARRAYS:
                _, low, high = ARRAYS[key]
                form.addRow(QLabel(key.replace("_", " ").title()))
                for i, value in enumerate(self.data[key]):
                    form.addRow(f"Sample {i + 1}", spin(value, low, high,
                                lambda v, k=key, n=i: self.change(k, v, n), 4 if key == "leap_distance" else 1))
            elif key == "patrol_ticks":
                form.addRow(NOTES[key], choice(["2", "4", "8", "16"], str(self.data[key]),
                                              lambda v: self.change("patrol_ticks", int(v))))
            else:
                form.addRow(NOTES[key], spin(self.data[key], *LIMITS[key],
                            lambda v, k=key: self.change(k, v),
                            4 if key in ("shot_speed", "plasma_speed") else 1))
        form.addRow(QLabel("Sprite pairs  /  shared across clips"))
        for slot in dict.fromkeys(self.slots):
            if slot >= MOTION["WALK_BETWEEN"]:
                continue
            box = QComboBox()
            for index in range(0, 170, 2):
                box.addItem(QIcon(QPixmap.fromImage(sprite(index))), f"{index:03d}")
            box.setIconSize(sprite(0).size())
            box.setCurrentIndex(self.mapped(slot) // 2)
            box.currentIndexChanged.connect(lambda i, s=slot: self.remap(s, i * 2))
            form.addRow(f"Slot {slot}", box)
        self.slider.setValue(0)
        self.refresh()

    def remap(self, slot, dest):
        frames = self.data["frames"]
        if slot == dest:
            frames.pop(str(slot), None)
        else:
            frames[str(slot)] = dest
        self.changed()
        self.refresh()

    def change(self, key, value, index=None):
        if index is None:
            self.data[key] = value
        else:
            self.data[key][index] = value
        self.changed()
        self.refresh()

    def durations(self):
        d, clip = self.data, self.name_clip
        air = d["jump_ticks"] * 12
        prep = d["jump_prepare"]
        pull = d["pull_times"]
        return {
            "Walk": [d["walk_ticks"]] * 4, "Run": [d["run_ticks"]] * 6,
            "Gun walk": [d["walk_ticks"]] * 4, "Draw gun": [4, 4, 12],
            "Crouch": [5, 20], "Gun crouch": [5, 20],
            "Standing jump": [prep - 8, 8, air, d["landing_ticks"]],
            "Forward jump": [prep - 8, 8, 30, 22],
            "Fall": [10 * d["fall_ticks"], 22],
            "Running leap": [12 * d["leap_ticks"], 22],
            "Pull up": [max(1, b-a) for a, b in zip(pull, pull[1:])] + [1],
            "Opening descent": d["drop_times"], "Roll": [d["roll_ticks"]*3] * 5,
            "Deploy": [(32-d["deploy_ticks"])*3, d["deploy_ticks"]*3],
            "Burst": [(d["blast_ticks"]-2)*3, 6], "Attack": [d["deploy_ticks"]*3],
            "Aim": [12, (d["fire_delay"]-4)*3], "Crouch fire": [12, (d["fire_delay"]-4)*3],
            "Landing": [d["landing_ticks"], 20],
            "Gap catch": [10, 12],
        }.get(clip, [12] * len(self.slots))

    def sample(self, t):
        d, clip = self.data, self.name_clip
        times = self.durations()
        local = t
        for i, length in enumerate(times):
            if local < length:
                break
            local -= length
        dx = dy = 0
        slot = self.slots[i]
        if clip == "Attack":
            slot = mutant_slot(mutant_attack(d["deploy_ticks"])[t // 3])
        elif clip == "Death":
            dx = min(i, 2) * 4
        elif clip == "Gap catch":
            dy = 37 - local * 4 if not i else 0
        if clip == "Standing jump" and i == 2:
            dy = motion_ticks(d["jump_arc"], d["jump_ticks"])[local]
        if clip == "Forward jump":
            dx = -30 if i < 2 else 30
            if i == 2:
                dx = -30 + (local // 2 + 1) * 4
                dy = FORWARD_RISE[min(local, 30 - local)]
                slot += 4 * sum(local >= tick for tick in (7, 15, 23))
            elif i == 3 and local >= 8:
                slot += 4
        if clip == "Running leap":
            if not i:
                slot += 4 * (local // (3 * d["leap_ticks"]))
            sample = min(12 * d["leap_ticks"], t)
            dx = motion_ticks(d["leap_distance"], d["leap_ticks"], 4)[sample] - d["leap_distance"][-1] // 2
            dy = motion_ticks(d["leap_arc"], d["leap_ticks"])[sample]
        elif clip == "Fall":
            dy = 32 - min(82, (t // d["fall_ticks"])**2)
        elif clip == "Pull up":
            dy = -pull_depths(list(accumulate(times[:-1], initial=0)))[t]
            dx = -8 if dy < -12 else -4 if dy < 0 else 0
        elif clip == "Opening descent":
            dx = [76,80,84,92,100,80,92,96][i] - 88
            dy = ([174,121,115,80,49,47,39,10][i] - 92) // 3
        elif clip == "Run":
            dx = (t * d["run_rate"] // 25 * 2 + 40) % 112 - 56
            if local >= (d["run_ticks"] + 1) // 2:
                slot = MOTION["RUN_BETWEEN"] + 8 * i
        elif clip in ("Walk", "Gun walk"):
            dx = i * 4 - 8 + (2 if local >= d["walk_ticks"] // 2 else 0)
            if clip == "Walk" and local >= d["walk_ticks"] // 2:
                slot = MOTION["WALK_BETWEEN"] + 8 * i
            if clip == "Gun walk" and local < d["walk_ticks"] // 2:
                slot += 4
                dx -= 2  # Half-step pixels are already shifted in the sheet.
        elif clip == "Roll":
            dx = i * 4 - 8
            if i < 4 and local >= 2 * d["roll_ticks"]:
                slot = MOTION["ROLL_BETWEEN"] + i * 4
        elif clip == "Deploy" and i == 1 and local < 12:
            slot = MOTION["DEPLOYING"] + (2 if local >= 6 else 0)
        elif clip in ("Shot", "Plasma"):
            dx = t * d[clip.lower() + "_speed"] // 3 - 24
        if slot == 52 and (clip != "Standing jump" or i == 3):
            slot = MOTION["TOUCHDOWN"]
        if slot == MOTION["TOUCHDOWN"] and local >= 8:
            slot += 4
        return slot, dx, dy

    def refresh(self):
        self.slider.setMaximum(sum(self.durations()) - 1)
        t = self.slider.value()
        slot, x, y = self.sample(t)
        self.info.setText(f"Tick {t} / {self.slider.maximum()}    •    {t/50:.2f} s    •    "
                          f"Slot {slot} → {self.mapped(slot)}    •    Offset {x}, {y}")
        self.canvas.update()


if __name__ == "__main__":
    raise SystemExit(launch(AnimationEditor))
