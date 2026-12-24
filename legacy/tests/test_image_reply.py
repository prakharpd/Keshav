import unittest

from backend.agent.need_web import classify_need
from backend.agent.image_reply import (
    bing_images_url,
    build_image_reply,
    downloads_dir,
    image_search_query,
    snapshot_image_indexes,
    strip_missing_download_markdown,
)
from backend.research.image_search import extract_image_count


class TestImageQuery(unittest.TestCase):
    def test_krishna_request_is_classified_as_images(self):
        need = classify_need("Show me the two images of krishna")
        self.assertTrue(need.needs_images)

    def test_count_two_images_of_krishna(self):
        self.assertEqual(extract_image_count("Show me the two images of krishna"), 2)

    def test_query_keeps_subject(self):
        self.assertEqual(
            image_search_query("Show me the two images of krishna").lower(),
            "krishna",
        )

    def test_can_you_is_stripped_from_subject(self):
        self.assertEqual(
            image_search_query("Can you show me 2 images of eren yeager").lower(),
            "eren yeager",
        )

    def test_bing_url_is_images_search(self):
        url = bing_images_url("Show me the two images of krishna")
        self.assertIn("bing.com/images/search", url)
        self.assertIn("krishna", url.lower())
        self.assertNotIn("krishna_image_1.jpg", url)


class TestImageReplyMarkdown(unittest.TestCase):
    def test_missing_files_are_not_emitted(self):
        text = build_image_reply("krishna", ["krishna_image_1.jpg", "krishna_image_2.jpg"])
        self.assertNotIn("/downloads/", text)
        self.assertNotIn("krishna_image_1.jpg", text)
        self.assertIn("could not download", text.lower())

    def test_strip_fake_download_markdown(self):
        raw = (
            "Here is the first image of Krishna: "
            "![Krishna Image 1](/downloads/krishna_image_1.jpg). "
            "And here is the second: "
            "![Krishna Image 2](/downloads/krishna_image_2.jpg)."
        )
        cleaned = strip_missing_download_markdown(raw)
        self.assertNotIn("/downloads/", cleaned)
        self.assertNotIn("krishna_image_1.jpg", cleaned)

    def test_existing_file_is_kept(self):
        folder = downloads_dir()
        folder.mkdir(parents=True, exist_ok=True)
        real = folder / "test_keep_image.png"
        real.write_bytes(b"png")
        try:
            text = build_image_reply("krishna", [real.name, "krishna_image_1.jpg"])
            self.assertIn(f"/downloads/{real.name}", text)
            self.assertNotIn("krishna_image_1.jpg", text)
        finally:
            real.unlink(missing_ok=True)


class TestSnapshotIndexes(unittest.TestCase):
    def test_skips_first_three_chrome_thumbs(self):
        snapshot = "\n".join(
            [
                '[0] img "Bing"',
                '[1] img "logo"',
                '[2] img "icon"',
                '[3] img "Krishna 1"',
                '[4] img "Krishna 2"',
            ]
        )
        self.assertEqual(snapshot_image_indexes(snapshot), [3, 4])


if __name__ == "__main__":
    unittest.main()
