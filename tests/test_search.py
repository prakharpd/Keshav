import base64
import unittest

from backend.web.rank import bm25_scores, select_evidence
from backend.web.passages import split_passages
from backend.web.html_text import tidy
from backend.web.hit import Hit
from backend.web.search import filter_hits
from backend.web.engine_bing import parse_bing, unwrap_bing
from backend.web.search_rank import rank_hits, results_look_off_topic
class TestSearchParsing(unittest.TestCase):
    def test_unwrap_bing_redirect(self):
        real = "https://en.wikipedia.org/wiki/Canberra"
        token = "a1" + base64.urlsafe_b64encode(real.encode()).decode().rstrip("=")
        wrapped = f"https://www.bing.com/ck/a?!&&p=abc&u={token}&ntb=1"
        self.assertEqual(unwrap_bing(wrapped), real)

    def test_unwrap_bing_leaves_normal_links(self):
        self.assertEqual(unwrap_bing("https://example.com/x"), "https://example.com/x")

    def test_parse_bing_results(self):
        real = "https://example.com/page"
        token = "a1" + base64.urlsafe_b64encode(real.encode()).decode().rstrip("=")
        page = f"""<html><body><ol id="b_results">
        <li class="b_algo"><h2><a href="https://www.bing.com/ck/a?u={token}">Example title</a></h2>
        <div class="b_caption"><p>Example snippet text here.</p></div></li>
        <li class="b_algo"><h2><a href="https://www.bing.com/search?q=x">Junk</a></h2></li>
        </ol></body></html>"""
        hits = parse_bing(page)
        self.assertEqual(hits[0].url, real)  # parse keeps every link; filter_hits drops search-engine pages later
        self.assertEqual([h.url for h in filter_hits(hits, 8)], [real])
        self.assertEqual(hits[0].title, "Example title")
        self.assertIn("snippet", hits[0].snippet)


class TestHitRanking(unittest.TestCase):
    def test_wikipedia_beats_random_blog_for_same_match(self):
        hits = [
            Hit("Canberra capital notes", "https://random-blog.example/canberra", "capital of australia"),
            Hit("Canberra", "https://en.wikipedia.org/wiki/Canberra", "capital of australia"),
        ]
        self.assertEqual(rank_hits(hits, "capital of australia")[0].host, "en.wikipedia.org")

    def test_off_topic_results_are_detected(self):
        hits = [
            Hit("South Korean won exchange rate", "https://a.example/x", "currency of korea"),
            Hit("Won (currency) - Wikipedia", "https://en.wikipedia.org/wiki/Won", "money"),
        ]
        self.assertTrue(results_look_off_topic(hits, "2023 cricket world cup winner"))

    def test_on_topic_results_pass(self):
        hits = [Hit("2023 Cricket World Cup final", "https://en.wikipedia.org/wiki/X", "Australia won the cricket world cup")]
        self.assertFalse(results_look_off_topic(hits, "2023 cricket world cup winner"))


class TestEvidenceRanking(unittest.TestCase):
    TEXT = (
        "The history of the city goes back many years. Many people lived there.\n\n"
        "The population of Canberra is about 450,000 people according to the census.\n\n"
        "The weather is mild in spring and cold in winter with some frost.\n\n"
        "Parks and gardens cover a large part of the area."
    )

    def test_split_passages_cuts_long_text(self):
        self.assertGreaterEqual(len(split_passages(self.TEXT * 4, max_chars=300)), 3)

    def test_bm25_prefers_matching_passage(self):
        passages = split_passages(self.TEXT, max_chars=100)
        scores = bm25_scores(passages, "population of canberra")
        self.assertIn("450,000", passages[scores.index(max(scores))])

    def test_select_evidence_respects_budget(self):
        chosen = select_evidence([("Source A", self.TEXT * 5)], "population canberra", 400)
        self.assertLessEqual(sum(len(p.text) for p in chosen), 700)
        self.assertTrue(any("450,000" in p.text for p in chosen))


class TestFreshEvidence(unittest.TestCase):
    OLD = "The prime minister leads the cabinet and chairs its meetings. " * 12
    NEW = "Sanae Takaichi succeeded Shigeru Ishiba as holder of the office on 21 October 2025. " * 8
    TEXT = OLD + "\n\n" + NEW + "\n\n" + OLD

    def test_recent_years_pull_up_the_passage_with_the_current_holder(self):
        plain = select_evidence([("A", self.TEXT)], "prime minister", 800)
        fresh = select_evidence([("A", self.TEXT)], "prime minister", 800, recent_years=("2026", "2025"))
        self.assertNotIn("Takaichi", " ".join(p.text for p in plain))
        self.assertIn("Takaichi", " ".join(p.text for p in fresh))


class TestReaderTidy(unittest.TestCase):
    def test_footnote_marks_are_removed(self):
        self.assertNotIn("[12]", tidy("Canberra is the capital[12] of Australia[3]."))

    def test_keeps_real_text(self):
        self.assertIn("capital", tidy("Canberra is the capital of Australia."))


if __name__ == "__main__":
    unittest.main()
