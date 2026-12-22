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


if __name__ == "__main__":
    unittest.main()
