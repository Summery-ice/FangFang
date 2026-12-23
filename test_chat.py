"""Offline regression tests for the actual desktop client."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pet
from PyQt5.QtWidgets import QApplication

APP = QApplication.instance() or QApplication([])


class PetTests(unittest.TestCase):
    def test_config(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "config.json"
            with patch.object(pet, "CONFIG_PATH", str(path)):
                for data, expected in [({"auto_chat_min": 5}, 300),
                                       ({"auto_chat_min": -1}, 0),
                                       ({"auto_chat_min": 5, "auto_chat_sec": 7}, 7)]:
                    pet.save_config(data)
                    self.assertEqual(pet.load_config()["auto_chat_sec"], expected)

    def test_assets(self):
        faces = pet.load_faces()
        for action in ("idle", "happy", "jump", "shy"):
            self.assertGreaterEqual(len(faces[action]), 2)
            self.assertTrue(all(not frame.isNull() for frame in faces[action]))
        self.assertFalse(pet.load_shadow().isNull())

    def test_colors(self):
        self.assertGreaterEqual(len(pet.pet_palettes()), 4)
        self.assertAlmostEqual(pet.hue_for_stops([350, 10], 0.25), 0)

    def setUp(self):
        self.cfg = dict(pet.DEFAULT_CONFIG, api_key="dummy")
        self.bridge = pet.LLMBridge(lambda: self.cfg)
        self.errors, self.results = [], []
        self.bridge.failed.connect(self.errors.append)
        self.bridge.done.connect(self.results.append)

    def test_no_key(self):
        self.cfg["api_key"] = ""
        self.bridge.ask("hi")
        self.assertTrue(self.errors)
        self.assertFalse(self.bridge._busy)

    @patch("requests.post")
    def test_stream(self, post):
        response = post.return_value.__enter__.return_value
        response.iter_lines.return_value = [
            b": ping", b'data: {"choices":[]}',
            'data: {"choices":[{"delta":{"content":"你好"}}]}'.encode(),
            b'data: {"choices":[{"delta":{"content":"!"}}]}', b"data: [DONE]"]
        for i in range(6):
            self.bridge._work(self.cfg, text=str(i))
        self.assertEqual(self.results[-1], "你好!")
        self.assertEqual(len(self.bridge._hist), 10)
        self.assertEqual(self.bridge._hist[0]["content"], "1")
        history = self.bridge._hist.copy()
        self.bridge._work(self.cfg, True)
        self.assertEqual(history, self.bridge._hist)
        self.assertEqual(len(post.call_args.kwargs["json"]["messages"]), 2)

    @patch("pet.log")
    @patch("requests.post")
    def test_failure(self, post, log):
        response = post.return_value.__enter__.return_value
        for lines in [[], [b"data: invalid"], [b'data: {"error":{}}']]:
            response.iter_lines.return_value = lines
            self.bridge._busy = True
            self.bridge._work(self.cfg, text="discard me")
            self.assertFalse(self.bridge._busy)
            self.assertEqual(self.bridge._hist, [])
        self.assertEqual(len(self.errors), 3)
        self.assertFalse(self.results)



class AnimationTests(unittest.TestCase):
    def test_frame_rate_independence(self):
        for fps in (30,60,120):
            m = pet.Motion(42)
            m.play("jump")
            for _ in range(fps//2):
                m.step(1/fps,80)
            self.assertAlmostEqual(m.phase,20)
            self.assertAlmostEqual(m.lift,32*4*(.34/.54)*(1-.34/.54))
            m.step(1)
            self.assertEqual(m.mode,"idle")

    def test_blink(self):
        m = pet.Motion()
        m.step(2.19)
        self.assertAlmostEqual(m.blink,1)
        m.step(.2)
        self.assertEqual(m.blink,0)

    def test_reduced(self):
        m = pet.Motion()
        m.play("jump")
        m.step(.45, reduced=True)
        self.assertEqual((m.lift,m.squeeze,m.lean),(0,0,0))

    def test_interrupt(self):
        m = pet.Motion()
        m.play("jump")
        m.step(.42)
        m.play("shy")
        before = m.pose
        m.step(.001)
        self.assertGreater(m.lift,29)
        self.assertLess(max(abs(a-b) for a,b in zip(before,m.pose)),.5)

    def test_chat_modes(self):
        m = pet.Motion()
        for name in ("think", "talk", "drag"):
            m.step(.3, task=name)
            self.assertEqual(m.mode,name)


class WindowTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for key, value in (("app_base", lambda: tmp.name),
                           ("CONFIG_PATH", str(Path(tmp.name) / "mochime4.json"))):
            obj = patch.object(pet, key, value)
            obj.start()
            self.addCleanup(obj.stop)
        with patch("pet.log"), patch.object(pet.QSystemTrayIcon, "show"):
            self.w = pet.PetWindow(dict(pet.DEFAULT_CONFIG))
        self.w.show()
        APP.processEvents()

    def tearDown(self):
        self.w.timer.stop()
        self.w.chat.hide()
        self.w.bubble.hide()
        self.w.hide()
        self.w.deleteLater()

    def test_settings(self):
        dialog = pet.SettingsDialog(dict(pet.DEFAULT_CONFIG))
        dialog.size_slider.setValue(350)
        dialog.flow.setValue(20)
        self.assertEqual(dialog.get_cfg()["pet_size"], 350)
        self.assertFalse(dialog.preview.pixmap().isNull())
        dialog.animation.stop()

    def test_pause_and_resume(self):
        self.w.toggle_visible()
        self.assertFalse(self.w.timer.isActive())
        self.w.toggle_visible()
        self.assertTrue(self.w.timer.isActive())

    def test_rest_and_pokes(self):
        w = self.w
        w.last_touch -= w.day.nap + 5
        w._tick()
        self.assertEqual(w.motion.mode, "sleep")
        self.assertEqual([w.poke() for _ in range(4)], [False, False, False, True])
        self.assertEqual(w.motion.action, "sulk")

    def test_memory_opt_in(self):
        w = self.w
        w._on_chat("你好")
        self.assertNotIn("你好", Path(w.journal).read_text(encoding="utf8"))
        w._cfg["remember"] = True
        w.remember.setChecked(True)
        w._on_chat("记住我喜欢看星星")
        w.notes.clear()
        w.restore_memory()
        self.assertEqual(w.notes, ["我喜欢看星星"])

    def test_draft(self):
        w = self.w
        w.chat.edit.setText("你好")
        w.chat._send()
        self.assertEqual(w.chat.edit.text(), "")
        self.assertEqual(w.llm._hist[-2]["content"], "你好")
        self.assertTrue(w.llm._hist[-1]["content"])
        w.chat.edit.setText("你好")
        w._cfg["api_key"] = "dummy"
        with patch.object(w.llm, "ask") as ask:
            w.chat._send()
            w.chat.edit.setText("下一条")
            w.chat._send()
            ask.assert_called_once_with("你好")
            w._on_chunk("回复")
            w._on_fail("失败")
            self.assertEqual(w.chat.edit.text(), "下一条")
            self.assertTrue(w.chat.send.isEnabled())
            self.assertFalse(w._flush.isActive())

    def test_motion(self):
        for state in ("jump", "happy", "shy"):
            self.w._set_state(state)
            self.w._last_frame -= 4
            self.w._tick()
            self.assertEqual(self.w._state, "idle")
        self.assertFalse(self.w.grab().isNull())

    def test_offscreen(self):
        self.w._cfg["pos"] = [-99999, -99999]
        self.w._apply_pos()
        self.assertIsNotNone(APP.screenAt(self.w.frameGeometry().center()))


if __name__ == "__main__":
    unittest.main()
