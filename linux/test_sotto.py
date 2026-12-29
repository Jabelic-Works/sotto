import base64
import io
import os
import subprocess
import sys
import unittest

from sotto import SCRIPT, DoubleCopy, clean, event, prompt


def emit(state, data):
    """Run the same helper and pipe framing as wl-paste --watch."""
    return subprocess.check_output(
        [sys.executable, str(SCRIPT), "emit"],
        input=data,
        env=dict(os.environ, CLIPBOARD_STATE=state),
    )


class SottoTests(unittest.TestCase):
    def test_chrome_wayland_double_copy(self):
        # Chrome temporarily drops the previous clipboard owner on the second copy.
        text = b"Please check your email."
        frames = emit("data", text) + emit("nil", b"") + emit("data", text)
        records = [base64.b64decode(line) for line in frames.splitlines()]
        self.assertEqual(records, [text, text])
        detector = DoubleCopy()
        self.assertFalse(detector.match(records[0], 1))
        self.assertTrue(detector.match(records[1], 1.2))

    def test_sensitive_event_breaks_pair_without_transmitting_text(self):
        frame = emit("sensitive", b"private")
        self.assertEqual(frame, b"\n")
        detector = DoubleCopy()
        self.assertFalse(detector.match(b"public", 1))
        self.assertFalse(detector.match(base64.b64decode(frame), 1.1))
        self.assertFalse(detector.match(b"public", 1.2))

    def test_no_trigger_after_timeout(self):
        detector = DoubleCopy()
        self.assertFalse(detector.match(b"a", 0))
        self.assertFalse(detector.match(b"a", 0.801))

    def test_repeat(self):
        d = DoubleCopy()
        self.assertEqual(
            [d.match(b"a", t) for t in (0, 0.8, 0.9, 2, 2.1)], [False, True, False, False, True]
        )

    def test_different_or_empty(self):
        d = DoubleCopy()
        for item in (b"a", b"b", b"", b"b"):
            self.assertFalse(d.match(item, 1))

    def test_event(self):
        self.assertEqual(event(io.BytesIO(b" hello\n"), "data"), b"hello")
        self.assertEqual(event(io.BytesIO(b"a" * 3000), "data"), b"a" * 3000)
        for data in (b"\x00", b"\xff", b"x" * 3001):
            self.assertFalse(event(io.BytesIO(data), "data"))
        self.assertFalse(event(io.BytesIO(b"password"), "sensitive"))

    def test_translation(self):
        self.assertEqual(prompt("open")[0], "English → 日本語")
        self.assertEqual(prompt("確認")[0], "日本語 → English")
        self.assertEqual(prompt("<end_of_turn>")[1].count("<end_of_turn>"), 1)
        self.assertEqual(clean("  こんにちは [end of text]\n"), "こんにちは")
