"""Qt shell and Vector bitmap decoding shared by the two editors."""
import json
import sys
from functools import lru_cache

import numpy as np
from PySide6.QtCore import QIODevice, QSaveFile, Qt
from PySide6.QtGui import QImage, QKeySequence
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFormLayout, QHBoxLayout, QLabel, QMainWindow,
    QMessageBox, QPushButton, QScrollArea, QSpinBox, QVBoxLayout, QWidget,
)

from project import BUILD, SOURCE, load


def image(indices, alpha=None):
    palette = np.frombuffer((BUILD / "POSES.BIN").read_bytes()[-16:], np.uint8).astype(int)
    colors = np.stack([palette & 7, (palette >> 3) & 7, palette >> 6], axis=1)
    rgb = (colors * 255 // [7, 7, 3])[indices]
    if alpha is None:
        alpha = np.full(indices.shape, 255)
    pixels = np.dstack((rgb, alpha)).astype(np.uint8)
    return QImage(pixels.tobytes(), pixels.shape[1], pixels.shape[0], QImage.Format_RGBA8888).copy()


@lru_cache(maxsize=32)
def background(name):
    filename = {"OPENING": "OPEN", "B2": "BRIDGE"}.get(name, name)
    raw = np.frombuffer((BUILD / f"{filename}.raw").read_bytes(), np.uint8)
    planes = raw.reshape(4, 32, 256).transpose(0, 2, 1)[:, ::-1]
    return image(np.unpackbits(planes, axis=2).transpose(1, 2, 0) @ [8, 4, 2, 1])


@lru_cache(maxsize=170)
def sprite(index):
    for start, sheet, offset in [(142, "RUN", 0), (112, "WORLD", 0), (90, "ROLL", 0),
                                 (88, "ACTIONS", 28), (86, "POSES", 28), (56, "EFFECTS", 0),
                                 (28, "ACTIONS", 0), (0, "POSES", 0)]:
        if index >= start:
            break
    raw = (BUILD / f"{sheet}.BIN").read_bytes()
    pos = (index - start + offset) * 1056
    planes = np.frombuffer(raw[pos:pos+1056], np.uint8).reshape(4, 3, 44, 2)
    return masked_image(planes)


@lru_cache(maxsize=64)
def motion_sprite(index):
    raw = (BUILD / "MOTION.raw").read_bytes()
    planes = np.frombuffer(raw, np.uint8, 1408, index * 1408).reshape(4, 4, 44, 2)
    return masked_image(planes[:, :3])


def masked_image(planes):
    bits = np.unpackbits(planes.transpose(3, 2, 1, 0)[:, ::-1], axis=2)
    return image(bits[1] @ [8, 4, 2, 1], (1 - bits[0, :, :, 0]) * 255)


def spin(value, low, high, callback, step=1):
    box = QSpinBox()
    box.setRange(low, high)
    box.setSingleStep(step)
    box.setKeyboardTracking(False)
    box.setValue(value)
    box.valueChanged.connect(callback)
    return box


def choice(items, current, callback):
    box = QComboBox()
    box.addItems(items)
    box.setCurrentText(current)
    box.currentTextChanged.connect(callback)
    return box


class Editor(QMainWindow):
    def __init__(self, title, name, validator):
        super().__init__()
        self.name = name
        self.validator = validator
        self.data = load(name)
        validator(self.data)
        self.path = SOURCE / (name + ".json")
        self.original = self.path.read_bytes()
        self.setWindowTitle(title + " [*]  |  Titan Jungle")
        self.resize(1110, 740)
        self.setMinimumSize(850, 600)
        center = QWidget()
        self.setCentralWidget(center)
        row = QHBoxLayout(center)
        self.left = QVBoxLayout()
        row.addLayout(self.left, 2)
        self.right = right = QVBoxLayout()
        row.addLayout(right, 1)
        self.heading = QLabel()
        self.heading.setObjectName("heading")
        right.addWidget(self.heading)
        self.scroll = QScrollArea()
        self.scroll.setMinimumWidth(318)
        self.scroll.setWidgetResizable(True)
        right.addWidget(self.scroll, 1)
        save = QPushButton("Save project    Ctrl+S")
        save.setShortcut(QKeySequence.Save)
        save.clicked.connect(self.save)
        right.addWidget(save)
        self.statusBar().showMessage(str(self.path))

    def new_form(self, heading):
        self.heading.setText(heading)
        panel = QWidget()
        form = QFormLayout(panel)
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        self.scroll.setWidget(panel)
        return form

    def changed(self):
        self.setWindowModified(True)
        self.statusBar().showMessage("Unsaved changes  •  Save, then run make to update the disk.")
        self.canvas.update()

    def save(self):
        try:
            self.validator(self.data)
            if self.path.read_bytes() != self.original:
                raise ValueError("Project changed on disk. Reopen the editor before editing again.")
            rows = [f"  {json.dumps(k)}: {json.dumps(v)}" for k, v in self.data.items()]
            text = ("{\n" + ",\n".join(rows) + "\n}\n").encode()
            file = QSaveFile(str(self.path))
            if not file.open(QIODevice.WriteOnly) or file.write(text) != len(text) or not file.commit():
                raise OSError(file.errorString())
            self.original = text
        except (ValueError, KeyError, OSError) as error:
            QMessageBox.warning(self, "Cannot save", str(error))
            return False
        self.setWindowModified(False)
        self.statusBar().showMessage("Saved. Run make to rebuild arcade.fdd.")
        return True

    def closeEvent(self, event):
        if self.isWindowModified():
            answer = QMessageBox.question(self, "Unsaved changes", "Save changes before closing?",
                                          QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
            if answer == QMessageBox.Cancel or (answer == QMessageBox.Save and not self.save()):
                event.ignore()
                return
        event.accept()


def style(app):
    app.setStyle("Fusion")
    app.setStyleSheet("""
        QWidget { background: #18222d; color: #e1ecf3; font: 14px 'Segoe UI'; }
        QPushButton, QComboBox, QSpinBox, QLineEdit { background: #293b4b; padding: 6px;
            border: 1px solid #486377; border-radius: 4px; }
        QPushButton:hover, QPushButton:checked { background: #116e70; }
        QLabel#heading { color: #83e5cd; font: bold 17px 'Segoe UI'; padding: 5px; }
        QListWidget { background: #121b24; padding: 3px; }
        QListWidget::item { padding: 5px; } QListWidget::item:selected { background: #166970; }
        QScrollArea { border: 0; }
    """)


def launch(window):
    app = QApplication(sys.argv)
    style(app)
    try:
        sprite(0)
        editor = window()
    except (OSError, KeyError, ValueError, TypeError) as error:
        QMessageBox.critical(None, "Cannot open project", f"{error}\nCheck project JSON and run make.")
        return 1
    editor.show()
    return app.exec()
