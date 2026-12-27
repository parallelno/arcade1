"""Titan Jungle collision and gameplay editor."""
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (QCheckBox, QComboBox, QHBoxLayout, QLabel, QLineEdit,
                               QListWidget, QPushButton, QWidget)

from editor import Editor, background, choice, launch, spin, sprite
from project import ICONS, LEVELS, SPECIAL, STAGES, actions_for, destinations, load, screen_headers

COLORS = {"Platform": "#65f4b4", "Quest": "#ffd36d", "Enemy": "#ff797e",
          "Exit": "#93caff", "Object": "#df9dff"}
LEVEL_NAMES = {10: "Low", 92: "Middle", 174: "High"}
NAMES = {"OPENING": "B1 • opening", "LEDGE": "B1 • return", "BRIDGE": "B2 • Holocube",
         "ARENA": "C1 • combat", "B2": "B2 • lift"}
HEIGHTS = {"Start": 174, "Descent": 174, "Drop": 10, "Holocube": 174, "Exit": 10,
           "Grab": 93, "Lower bot": 10, "Upper bot": 174, "Mine": 10, "Acid": 10,
           "Barrier": 92, "Mist": 92, "Pit left": 92, "Pit right": 92, "Sentry": 56,
           "Right shelf": 174, "Upper shelf": 174, "Lower shelf": 10}
OBJECT_SPRITES = {"Start": 0, "Holocube": 110, "Lower bot": 56, "Upper bot": 56,
                  "Mine": 134, "Acid": 140, "Sentry": 132, "Mist": 134}


class MapView(QWidget):
    def __init__(self, editor):
        super().__init__()
        self.editor = editor
        self.setMinimumSize(360, 360)
        self.setMouseTracking(True)
        self.drag = None

    def position(self, event):
        point = event.position() - self.origin
        return round(point.x()/self.scale), 256 - round(point.y()/self.scale)

    def mousePressEvent(self, event):
        x, y = self.position(event)
        candidates = [(abs(x-xx)+abs(y-yy), row, handle) for xx, yy, row, handle in self.handles]
        if candidates:
            distance, row, handle = min(candidates)
            if distance <= 14:
                self.editor.list.setCurrentRow(row)
                self.drag = handle

    def mouseReleaseEvent(self, event):
        self.drag = None

    def mouseMoveEvent(self, event):
        x, y = self.position(event)
        self.editor.coords.setText(f"X {x:3}   Y {y:3}")
        if self.drag is not None and self.drag in self.editor.boxes:
            self.editor.boxes[self.drag].setValue(round(x / 4)*4)

    def paintEvent(self, event):
        e = self.editor
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#0e171e"))
        size = min(self.width(), self.height())
        self.origin = QPoint((self.width()-size)//2, (self.height()-size)//2)
        self.scale = size/256
        p.translate(self.origin)
        p.scale(self.scale, self.scale)
        p.drawImage(0, 0, background(e.room_id))
        self.handles = []
        if e.grid.isChecked():
            p.setPen(QPen(QColor(255, 255, 255, 45), 0))
            for c in range(0, 256, 16):
                p.drawLine(c, 0, c, 256)
                p.drawLine(0, c, 256, c)
        for row, (kind, index) in enumerate(e.rows):
            if not e.layers[kind].isChecked():
                continue
            selected = row == e.list.currentRow()
            color = QColor("white" if selected else COLORS[kind])
            p.setPen(QPen(color, 1.5 if selected else 0.8))
            room = e.room
            icon = None
            if kind == "Platform":
                a, b = room["floors"][index]
                if a == 255:
                    continue
                y = e.levels[index]
                spans = [(a, b)]
                obj = room.get("objects", {})
                if e.room_id == "C5" and index == 1:
                    spans = [(0, obj["Pit left"]), (obj["Pit right"], 232)]
                if e.room_id == "BRIDGE" and index == 2:
                    spans.append((obj["Pit left"], obj["Pit right"]))
                if "Right shelf" in obj and index == 2:
                    spans.append((obj["Right shelf"], 232))
                if e.room_id in ("OPENING", "LEDGE") and index != 1:
                    shelf = "Upper shelf" if index == 2 else "Lower shelf"
                    spans.append((e.data["OPENING"]["objects"][shelf], 232))
                for start, end in spans:
                    p.drawLine(start, 256-y, end, 256-y)
                if e.room_id != "C5" or index != 1:
                    for handle, x in enumerate((a, b)):
                        p.fillRect(x-2, 254-y, 4, 4, color)
                        self.handles.append((x, y, row, handle))
                continue
            if kind == "Exit":
                dest, y = room["exits"][index]
                if dest == "0":
                    continue
                x = index*232
            elif kind == "Enemy":
                x, y, human = room["enemies"][index]
                icon = 112 if human else 56
                if not human:
                    p.drawLine(x-8, 256-y, x+8, 256-y)
            elif kind == "Quest":
                x, y, _, name, _ = room["points"][index]
                icon = ICONS.get(name)
                p.drawLine(x-20, 258-y, x+20, 258-y)
            else:
                x = room["objects"][index]
                y = HEIGHTS[index]
                if e.room_id == "BRIDGE" and index in ("Pit left", "Pit right"):
                    y = 174
                if e.room_id in ("ARENA", "LEDGE") and index == "Start":
                    y = 10
                if e.room_id == "ARENA" and index == "Exit":
                    y = 174
                if index == "Barrier" and e.room_id != "C3":
                    y = 174
                icon = OBJECT_SPRITES.get(index)
            self.handles.append((x, y, row, 0))
            if icon is not None:
                p.drawImage(x, 212-y, sprite(e.mapping.get(str(icon), icon)))
            p.drawRect(QRect(x, 212-y, 24, 44))
            p.fillRect(x-2, 254-y, 5, 5, color)
        p.end()


class ScreenEditor(Editor):
    def __init__(self):
        super().__init__("Screen editor", "screens", screen_headers)
        self.mapping = load("animation")["frames"]
        bar = QHBoxLayout()
        self.left.addLayout(bar)
        self.selector = QComboBox()
        for name in sorted(self.data, key=lambda n: NAMES.get(n, n)):
            self.selector.addItem(NAMES.get(name, name), name)
        bar.addWidget(self.selector, 1)
        self.grid = QCheckBox("Grid")
        bar.addWidget(self.grid)
        self.coords = QLabel("X   0   Y   0")
        self.coords.setMinimumWidth(116)
        bar.addWidget(self.coords)
        self.canvas = MapView(self)
        self.left.addWidget(self.canvas, 1)
        self.grid.toggled.connect(self.canvas.update)
        toggles = QHBoxLayout()
        self.left.addLayout(toggles)
        self.layers = {}
        for name, color in COLORS.items():
            box = QCheckBox(name)
            box.setChecked(True)
            box.setStyleSheet("color:" + color)
            box.toggled.connect(self.canvas.update)
            toggles.addWidget(box)
            self.layers[name] = box
        self.list = QListWidget()
        self.right.insertWidget(0, self.list, 1)
        buttons = QHBoxLayout()
        self.right.insertLayout(1, buttons)
        self.buttons = []
        for text, fn in [("+ Enemy", self.add_enemy), ("+ Quest", self.add_point), ("Remove", self.remove)]:
            button = QPushButton(text)
            button.clicked.connect(fn)
            self.buttons.append(button)
            buttons.addWidget(button)
        self.list.currentRowChanged.connect(self.inspect)
        self.selector.currentIndexChanged.connect(self.select)
        self.selector.setCurrentIndex(self.selector.findData("D1"))

    def select(self):
        self.room_id = self.selector.currentData()
        self.room = self.data[self.room_id]
        if self.room_id == "LEDGE":
            self.room = dict(self.room, floors=self.data["OPENING"]["floors"])
        self.levels = (10, 93, 174) if self.room_id in ("OPENING", "LEDGE") else LEVELS
        if self.room_id == "BRIDGE":
            self.levels = (10, 91, 174)
        self.rebuild(0)

    def rebuild(self, row):
        r = self.room
        self.rows = ([("Platform", i) for i in range(3)] +
                     [("Exit", i) for i in range(len(r.get("exits", [])))] +
                     [("Object", key) for key in r.get("objects", {})] +
                     [("Enemy", i) for i in range(len(r.get("enemies", [])))] +
                     [("Quest", i) for i in range(len(r.get("points", [])))])
        self.list.clear()
        self.list.addItems([""]*len(self.rows))
        self.update_labels()
        self.buttons[0].setEnabled("enemies" in r and len(r["enemies"]) < 2)
        self.buttons[1].setEnabled("points" in r)
        self.list.setCurrentRow(min(row, len(self.rows)-1))

    def update_labels(self):
        for n, (kind, index) in enumerate(self.rows):
            if kind == "Platform":
                a, b = self.room["floors"][index]
                detail = ["Low", "Middle", "High"][index] + ("  —" if a == 255 else f"  {a}–{b}")
                if self.room_id == "C5" and index == 1:
                    detail = "Middle • split"
            elif kind == "Exit":
                detail = ["Left", "Right"][index] + " → " + self.room["exits"][index][0]
            elif kind == "Object":
                detail = f"{index}  {self.room['objects'][index]}"
            elif kind == "Enemy":
                x, y, human = self.room["enemies"][index]
                detail = f"{'Mutant' if human else 'Stunbot'}  {x}, {y}"
            else:
                x, y, action, _, text = self.room["points"][index]
                detail = f"{text or action}  {x}, {y}"
            item = self.list.item(n)
            item.setText(f"{kind}   {detail}")
            item.setForeground(QColor(COLORS[kind]))

    def edit(self, record, index, value):
        record[index] = value
        self.changed()
        self.update_labels()

    def inspect(self, row):
        if row < 0:
            return
        self.canvas.update()
        self.boxes = {}
        kind, i = self.rows[row]
        self.buttons[2].setEnabled(kind in ("Quest", "Enemy"))
        form = self.new_form(f"{self.selector.currentText()}   /   {kind}")
        r = self.room

        def coord(label, record, key, handle=0, lo=0, hi=232):
            box = spin(record[key], lo, hi, lambda v: self.edit(record, key, v), 4)
            self.boxes[handle] = box
            form.addRow(label, box)

        if kind == "Platform":
            span = r["floors"][i]
            form.addRow("Height", QLabel(str(self.levels[i])))
            if self.room_id == "C5" and i == 1:
                form.addRow(QLabel("Adjust Pit left and Pit right instead."))
                return
            if self.room_id in SPECIAL and span[0] == 255:
                form.addRow(QLabel("No platform on this intro layer."))
                return
            if self.room_id in STAGES and self.room_id != "D1":
                box = QCheckBox("Enabled")
                box.setChecked(span[0] != 255)
                box.toggled.connect(lambda on: self.toggle_floor(i, on))
                form.addRow(box)
            if span[0] != 255:
                coord("Left", span, 0)
                coord("Right", span, 1, 1)
        elif kind == "Object":
            coord(i, r["objects"], i, lo=12 if i in ("Mist", "Grab") else 0)
        elif kind == "Exit":
            link = r["exits"][i]
            form.addRow("Destination", choice(destinations(self.room_id, i), link[0],
                                              lambda v: self.link(i, v)))
            if link[0] != "0":
                form.addRow("Height", choice(["10", "92", "174"], str(link[1]),
                                             lambda v: self.edit(link, 1, int(v))))
        else:
            enemy = kind == "Enemy"
            record = r["enemies" if enemy else "points"][i]
            coord("X", record, 0, lo=8 if enemy else 0, hi=224 if enemy else 232)
            form.addRow("Level", choice(list(LEVEL_NAMES.values()), LEVEL_NAMES[record[1]],
                        lambda v: self.edit(record, 1, LEVELS[list(LEVEL_NAMES.values()).index(v)])))
            if enemy:
                form.addRow("Type", choice(["Stunbot", "Mutant"], ["Stunbot", "Mutant"][record[2]],
                            lambda v: self.edit(record, 2, int(v == "Mutant"))))
            else:
                form.addRow("Action", choice(actions_for(self.room_id), record[2], lambda v: self.edit(record, 2, v)))
                form.addRow("Icon", choice(["0", *ICONS], record[3], lambda v: self.edit(record, 3, v)))
                field = QLineEdit(record[4])
                field.setMaxLength(28)
                field.textEdited.connect(lambda v: self.edit(record, 4, v.upper()))
                form.addRow("Label", field)

    def link(self, i, target):
        height = self.room["exits"][i][1] or 10
        if target == "ARENA":
            height = 174
        self.edit(self.room["exits"], i, [target, 0 if target == "0" else height])
        self.inspect(self.list.currentRow())

    def toggle_floor(self, i, on):
        self.edit(self.room["floors"], i, [0, 232] if on else [255, 0])
        self.inspect(self.list.currentRow())

    def add_enemy(self):
        self.room["enemies"].append([112, 10, 0])
        self.changed()
        self.rebuild(len(self.rows)-len(self.room["points"]))

    def add_point(self):
        self.room["points"].append([112, 10, "GENERATOR", "0", "ENERGY GENERATOR"])
        self.changed()
        self.rebuild(len(self.rows))

    def remove(self):
        row = self.list.currentRow()
        kind, i = self.rows[row]
        self.room["enemies" if kind == "Enemy" else "points"].pop(i)
        self.changed()
        self.rebuild(row)


if __name__ == "__main__":
    raise SystemExit(launch(ScreenEditor))
