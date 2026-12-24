from pathlib import Path
from unittest.mock import MagicMock, patch
import tempfile
import unittest

from backend.agent.picture_browser import picture_indexes
from backend.agent.picture_flow import run_images
from backend.web import pictures


PNG_BYTES = b"\x89PNG" + b"x" * 5000


def fake_reply(kind="image/png", data=PNG_BYTES, ok=True):
    reply = MagicMock()
    reply.ok = ok
    reply.headers = {"content-type": kind}
    reply.raw.read.return_value = data
    return reply


class TestPictureTiles(unittest.TestCase):
    def test_skips_first_tiles_and_blog_thumbs(self):
        snap = "\n".join(
            [f'[{i}] img "tile {i}"' for i in range(1, 4)]
            + ['[4] img "why do pandas sleep"', '[5] img "red panda on a branch"', '[6] img "red panda cub"']
        )
        self.assertEqual(picture_indexes(snap, 2), [5, 6])

    def test_few_tiles_are_not_skipped(self):
        snap = '[1] img "sung jin woo"\n[2] img "sung jin woo art"'
        self.assertEqual(picture_indexes(snap, 2), [1, 2])


class TestSavePictures(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        patcher = patch.object(pictures.config, "DOWNLOADS_DIR", self.folder.name)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.folder.cleanup)

    def test_saves_a_real_picture(self):
        rows = [{"image": "https://x.test/a.png", "thumbnail": "https://x.test/t.png"}]
        with patch.object(pictures, "search_pictures", return_value=rows), \
                patch.object(pictures.requests, "get", return_value=fake_reply()):
            names = pictures.save_pictures("panda", 2)
        self.assertEqual(len(names), 1)
        self.assertTrue((Path(self.folder.name) / names[0]).is_file())

    def test_rejects_svg_and_html(self):
        for kind in ("image/svg+xml", "text/html"):
            with patch.object(pictures.requests, "get", return_value=fake_reply(kind)):
                self.assertIsNone(pictures.download("https://x.test/a"))

    def test_rejects_tiny_files(self):
        with patch.object(pictures.requests, "get", return_value=fake_reply(data=b"abc")):
            self.assertIsNone(pictures.download("https://x.test/a.png"))

    def test_uses_thumbnail_when_full_picture_fails(self):
        rows = [{"image": "https://x.test/big.png", "thumbnail": "https://x.test/small.png"}]
        replies = {"https://x.test/big.png": fake_reply(ok=False), "https://x.test/small.png": fake_reply()}
        with patch.object(pictures, "search_pictures", return_value=rows), \
                patch.object(pictures.requests, "get", side_effect=lambda url, **kw: replies[url]):
            names = pictures.save_pictures("panda", 1)
        self.assertEqual(len(names), 1)


class TestPictureFlow(unittest.TestCase):
    def answer_of(self, events):
        return [e for e in events if e["type"] == "answer"][0]["text"]

    def test_shows_saved_pictures(self):
        with patch("backend.agent.picture_flow.save_pictures", return_value=["picture_ab.png"]):
            events = list(run_images(None, "red panda", 2))
        self.assertIn("![red panda](/downloads/picture_ab.png)", self.answer_of(events))

    def test_falls_back_to_browser_then_gives_up_politely(self):
        def nothing_found(subject, count):
            return []
            yield  # makes this a generator

        with patch("backend.agent.picture_flow.save_pictures", return_value=[]), \
                patch("backend.agent.picture_flow.save_from_browser", nothing_found):
            events = list(run_images(None, "red panda", 2))
        self.assertIn("could not save", self.answer_of(events))


if __name__ == "__main__":
    unittest.main()
