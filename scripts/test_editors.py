"""Exercise the actual Qt views and save paths without modifying project data."""
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox, QSpinBox

from anim_editor import MOTION, AnimationEditor
from editor import motion_sprite, sprite, style
from project import load, screen_headers
from screen_editor import ScreenEditor


class EditorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication(["editors", "-platform", "offscreen"])
        style(cls.app)

    def open_window(self, editor):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        window = editor()
        window.path = Path(folder.name) / window.path.name
        window.path.write_bytes(window.original)
        window.show()
        self.app.processEvents()
        self.addCleanup(window.close)
        self.addCleanup(window.setWindowModified, False)
        return window

    def test_playback_and_shared_slots(self):
        w = self.open_window(AnimationEditor)
        for index in range(170):
            self.assertFalse(sprite(index).isNull())
        for entity in range(w.entity.count()):
            w.entity.setCurrentIndex(entity)
            for clip in range(w.clip.count()):
                w.clip.setCurrentIndex(clip)
                for t in range(w.slider.maximum() + 1):
                    slot, _, _ = w.sample(t)
                    if slot >= MOTION["WALK_BETWEEN"]:
                        self.assertFalse(motion_sprite(slot - MOTION["WALK_BETWEEN"]).isNull())
                    else:
                        self.assertIn(slot, range(0, 170, 2))
                w.slider.setValue(w.slider.maximum())
                w.canvas.grab()
        w.entity.setCurrentText("Runner")
        w.clip.setCurrentText("Walk")
        w.play.click()
        QTest.qWait(65)
        self.assertGreater(w.slider.value(), 0)
        w.scrub(1)
        self.assertFalse(w.timer.isActive())
        w.scroll.widget().findChild(QSpinBox).setValue(12)
        w.remap(4, 8)
        self.assertTrue(w.save())
        saved = json.loads(w.path.read_bytes())
        self.assertEqual(saved["walk_ticks"], 12)
        self.assertEqual(saved["frames"]["4"], 8)

    def test_armed_waist_alignment(self):
        w = self.open_window(AnimationEditor)
        w.clip.setCurrentText("Gun walk")
        slots = {w.sample(t)[0] for t in range(w.slider.maximum() + 1)}
        self.assertEqual(len(slots), 8)
        for facing in (0, 2):
            poses = []
            for slot in slots:
                slot += facing
                walk = motion_sprite(slot - MOTION["WALK_BETWEEN"])
                pose = walk.copy(2 if (slot - MOTION["GUN_WALK"]) & 4 else 0, 0, 20, 44)
                self.assertNotIn(pose, poses)
                poses.append(pose)
                # At least three columns must connect the belt to the legs.
                for y in range(20, 26):
                    overlap = sum(pose.pixelColor(x, y).alpha() > 0 and
                                  pose.pixelColor(x, y+1).alpha() > 0 for x in range(20))
                    self.assertGreaterEqual(overlap, 3, (slot, y))

    def test_rooms_drag_and_quest(self):
        w = self.open_window(ScreenEditor)
        for index in range(w.selector.count()):
            w.selector.setCurrentIndex(index)
            for row in range(w.list.count()):
                w.list.setCurrentRow(row)
            w.canvas.grab()
        w.selector.setCurrentIndex(w.selector.findData("D1"))
        canvas = w.canvas
        canvas.grab()
        x = w.room["floors"][1][1]
        start = canvas.origin + QPoint(round(x * canvas.scale), round(164 * canvas.scale))
        QTest.mousePress(canvas, Qt.LeftButton, pos=start)
        end = start - QPoint(round(8 * canvas.scale), 0)
        QTest.mouseMove(canvas, end)
        QTest.mouseRelease(canvas, Qt.LeftButton, pos=end)
        self.assertEqual(w.room["floors"][1][1], x - 8)
        w.buttons[1].click()
        w.boxes[0].setValue(128)
        self.assertTrue(w.save())
        self.assertEqual(json.loads(w.path.read_bytes())["D1"]["points"][-1][0], 128)
        w.buttons[2].click()
        w.list.setCurrentRow(1)
        w.boxes[1].setValue(232)
        with patch.object(QMessageBox, "warning"):
            self.assertFalse(w.save())
            self.assertEqual(w.path.read_bytes(), w.original)
            w.boxes[1].setValue(x)
            w.path.write_bytes(w.original + b"\n")
            self.assertFalse(w.save())
            self.assertEqual(w.path.read_bytes(), w.original + b"\n")

    def test_crossing_requires_support_on_both_sides(self):
        data = load("screens")
        data["B3"]["floors"][0][0] = 12
        with self.assertRaisesRegex(ValueError, "A3 -> B3: no floor in B3 at X 8"):
            screen_headers(data)
        data = load("screens")
        data["A3"]["floors"][0][1] = 228
        with self.assertRaisesRegex(ValueError, "A3 -> B3: no floor in A3 at X 232"):
            screen_headers(data)


if __name__ == "__main__":
    unittest.main()
