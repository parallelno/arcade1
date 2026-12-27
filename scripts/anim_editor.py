"""Inspect and tune the animation slots used by the 8080 game."""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QCheckBox, QComboBox, QHBoxLayout, QLabel, QPushButton,
                               QSlider, QWidget)

from editor import Editor, choice, launch, spin, sprite
from project import ARRAYS, ICONS, LIMITS, animation_header, motion_ticks

CLIPS = {
    "Runner": {
        "Walk": ([4, 8, 12, 16], "walk_ticks"),
        "Run": (list(range(142, 166, 4)), "run_rate run_ticks"),
        "Running leap": ([86, 52], "leap_ticks leap_arc leap_distance"),
        "Standing jump": ([52, 24, 20, 52], "jump_prepare jump_ticks jump_arc landing_ticks"),
        "Moving jump": ([86, 52], "jump_ticks jump_arc jump_range"),
        "Fall": ([166, 52], "fall_ticks"),
        "Pull up": ([36, 88, 36, 40, 40, 40, 44, 44, 44], "pull_times"),
        "Opening descent": ([70, 72, 74, 74, 76, 78, 80, 82], "drop_times"),
        "Roll": ([90, 94, 98, 102, 106], "roll_ticks"),
        "Aim": ([28, 0], "fire_delay"),
        "Crouch fire": ([32, 24], "fire_delay"),
        "Idle": ([0], ""), "Bridge reach": ([84], ""), "Hurt": ([68], ""),
        "Gap catch": ([86, 88, 36], ""), "Landing": ([52, 0], "landing_ticks"),
    },
    "Stunbot": {"Deploy": ([56, 58], "deploy_ticks patrol_ticks"), "Burst": ([60, 62], "blast_ticks")},
    "Mutant": {"Patrol": ([112, 114], "patrol_ticks"), "Burst": ([60, 62], "blast_ticks")},
    "Projectiles": {"Shot": ([64], "shot_speed"), "Plasma": ([66], "plasma_speed")},
    "World": {name.title(): ([index], "") for name, index in ICONS.items() if name != "MUTANT"}
             | {"Holocube": ([110], "")},
}
NOTES = {
    "walk_ticks": "Walk step ticks", "run_rate": "Run rate (×4 px/s)",
    "leap_ticks": "Ticks per sample",
    "jump_prepare": "Wind-up ticks", "jump_ticks": "Ticks per sample",
    "jump_range": "Travel limit (px)", "landing_ticks": "Idle recovery ticks",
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
        img = sprite(e.mapped(slot))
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
                            4 if key in ("jump_range", "shot_speed", "plasma_speed") else 1))
        form.addRow(QLabel("Sprite pairs  /  shared across clips"))
        for slot in dict.fromkeys(self.slots):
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
            "Standing jump": [prep - 8, 8, air, d["landing_ticks"]],
            "Moving jump": [air, 22], "Fall": [10 * d["fall_ticks"], 22],
            "Running leap": [12 * d["leap_ticks"], 22],
            "Pull up": [max(1, b-a) for a, b in zip(pull, pull[1:])] + [1],
            "Opening descent": d["drop_times"], "Roll": [d["roll_ticks"]*3] * 5,
            "Deploy": [(32-d["deploy_ticks"])*3, d["deploy_ticks"]*3],
            "Burst": [(d["blast_ticks"]-2)*3, 6], "Patrol": [d["patrol_ticks"]*12]*2,
            "Aim": [12, (d["fire_delay"]-4)*3], "Crouch fire": [12, (d["fire_delay"]-4)*3],
            "Landing": [d["landing_ticks"], 20],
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
        if (clip == "Standing jump" and i == 2) or (clip == "Moving jump" and i == 0):
            dy = motion_ticks(d["jump_arc"], d["jump_ticks"])[local]
        if clip == "Running leap":
            sample = min(12 * d["leap_ticks"], t)
            dx = motion_ticks(d["leap_distance"], d["leap_ticks"], 4)[sample] - d["leap_distance"][-1] // 2
            dy = motion_ticks(d["leap_arc"], d["leap_ticks"])[sample]
        elif clip == "Moving jump":
            travel = min((t*3 + 4) & ~3, d["jump_range"]) if i == 0 else d["jump_range"]
            dx = travel - d["jump_range"] // 2
        elif clip == "Fall":
            dy = 32 - min(82, (t // d["fall_ticks"])**2)
        elif clip == "Pull up":
            dy = -37 + max(0, i-1)*5
        elif clip == "Opening descent":
            dx = [76,80,84,92,100,80,92,96][i] - 88
            dy = ([174,121,115,80,49,47,39,10][i] - 92) // 3
        elif clip == "Run":
            dx = (t * d["run_rate"] // 25 * 2 + 40) % 112 - 56
        elif clip == "Walk":
            dx = i * 4 - 8 + (2 if local >= d["walk_ticks"] // 2 else 0)
        elif clip == "Roll":
            dx = i * 4 - 8
        elif clip in ("Shot", "Plasma"):
            dx = t * d[clip.lower() + "_speed"] // 3 - 24
        return self.slots[i], dx, dy

    def refresh(self):
        self.slider.setMaximum(sum(self.durations()) - 1)
        t = self.slider.value()
        slot, x, y = self.sample(t)
        self.info.setText(f"Tick {t} / {self.slider.maximum()}    •    {t/50:.2f} s    •    "
                          f"Slot {slot} → {self.mapped(slot)}    •    Offset {x}, {y}")
        self.canvas.update()


if __name__ == "__main__":
    raise SystemExit(launch(AnimationEditor))
