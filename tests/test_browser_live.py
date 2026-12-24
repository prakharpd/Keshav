"""The live view pieces that need no real browser: the video stream, scrolling, keys."""

import base64
import threading
import unittest
from unittest.mock import MagicMock, patch

from backend.browser import screencast, user_input
from backend.browser.user_input import press_key

FRAME = {"sessionId": 7, "data": base64.b64encode(b"JPEGDATA").decode()}


class TestVideoStream(unittest.TestCase):
    def setUp(self):
        screencast.forget_picture()

    def test_each_picture_ends_with_the_next_boundary(self):
        stream = screencast.video_stream()
        self.assertEqual(next(stream), screencast.BOUNDARY)  # the stream opens with a boundary
        screencast.on_frame(MagicMock(), FRAME)
        chunk = next(stream)
        self.assertIn(b"Content-Length: 8", chunk)
        self.assertTrue(chunk.endswith(b"JPEGDATA\r\n" + screencast.BOUNDARY))

    def test_frame_is_acknowledged_so_chrome_sends_the_next_one(self):
        cdp = MagicMock()
        screencast.on_frame(cdp, FRAME)
        cdp.send.assert_called_once_with("Page.screencastFrameAck", {"sessionId": 7})

    def test_closing_the_browser_ends_the_stream(self):
        stream = screencast.video_stream()
        next(stream)
        threading.Timer(0.1, screencast.forget_picture).start()
        self.assertEqual(list(stream), [])


class TestScrolling(unittest.TestCase):
    def setUp(self):
        user_input.scroll_waiting.update(dx=0.0, dy=0.0, x=None, y=None, queued=False)

    @patch("backend.browser.user_input.send_to_browser")
    def test_many_small_scrolls_become_one_browser_call(self, send):
        for _ in range(10):
            user_input.add_scroll(0, 30, 100, 200)
        self.assertEqual(send.call_count, 1)
        self.assertEqual(user_input.scroll_waiting["dy"], 300.0)

    @patch("backend.browser.user_input.peek_session")
    def test_the_wheel_gets_the_sum_and_the_queue_is_cleared(self, peek):
        user_input.add_scroll(0, 40, 10, 20)
        user_input.scroll_waiting["dy"] += 60
        user_input.do_scroll()
        peek.return_value.page.mouse.wheel.assert_called_once_with(0.0, 100.0)
        self.assertFalse(user_input.scroll_waiting["queued"])


class TestKeys(unittest.TestCase):
    def press(self, key, modifiers=None):
        session = MagicMock()
        press_key(session, key, modifiers)
        return [call.args[0] for call in session.page.keyboard.press.call_args_list]

    def test_space_and_shortcuts(self):
        self.assertEqual(self.press(" "), ["Space"])
        self.assertEqual(self.press("a", {"ctrl": True}), ["Control+a"])

    def test_a_modifier_alone_sends_nothing(self):
        self.assertEqual(self.press("Shift"), [])


if __name__ == "__main__":
    unittest.main()
