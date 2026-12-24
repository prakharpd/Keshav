"""A message with two jobs becomes a plan with two steps."""

import unittest

from backend.agent.dispatch import join_answers
from backend.agent.router import route
from backend.agent.router_rules import picture_count
from tests.fake_llm import ScriptedLLM, job, make_turn, plan

KRISHNA = "tell me about krishna and show me 2 pictures"


def modes(llm, message):
    return [(step.mode, step.query, step.count) for step in route(make_turn(llm, message))]


class TestTwoJobs(unittest.TestCase):
    def test_model_plan_with_two_jobs_is_kept(self):
        llm = ScriptedLLM([plan(job("lookup", "Krishna"), job("images", "Krishna", 2))])
        self.assertEqual(modes(llm, KRISHNA), [("lookup", "Krishna", 0), ("images", "Krishna", 2)])

    def test_weak_model_that_says_research_still_gets_both_jobs(self):
        llm = ScriptedLLM([plan(job("lookup", "Krishna"))])
        self.assertEqual(modes(llm, KRISHNA), [("lookup", "Krishna", 0), ("images", "Krishna", 2)])

    def test_picture_request_with_a_question_gets_a_lookup_too(self):
        message = "show me 2 pictures of the taj mahal and tell me when it was built"
        llm = ScriptedLLM([plan(job("images", "taj mahal", 2))])
        self.assertEqual([m for m, _q, _c in modes(llm, message)], ["images", "lookup"])

    def test_a_job_sentence_does_not_carry_the_other_jobs_words(self):
        llm = ScriptedLLM([plan(job("lookup", "Krishna", ask=KRISHNA), job("images", "Krishna", 2))])
        steps = route(make_turn(llm, KRISHNA))
        self.assertEqual(steps[0].ask, "Tell me about Krishna.")

    def test_a_new_topic_does_not_pull_in_the_old_chat_topic(self):
        history = [{"role": "user", "content": "tell me about the eiffel tower"}, {"role": "assistant", "content": "It is in Paris."}]
        llm = ScriptedLLM([plan(job("research", "Eiffel Tower height"))])
        steps = route(make_turn(llm, "solid state batteries", history), "research")
        self.assertEqual(steps[0].query, "solid state batteries")

    def test_a_follow_up_may_use_the_old_chat_topic(self):
        history = [{"role": "user", "content": "tell me about the eiffel tower"}, {"role": "assistant", "content": "It is in Paris."}]
        llm = ScriptedLLM([plan(job("lookup", "Eiffel Tower height"))])
        steps = route(make_turn(llm, "how tall is it", history))
        self.assertIn("Eiffel", steps[0].query)

    def test_one_job_stays_one_job(self):
        llm = ScriptedLLM([plan(job("lookup", "Eiffel Tower"))])
        self.assertEqual(len(route(make_turn(llm, "tell me about the eiffel tower"))), 1)

    def test_a_computer_job_is_never_mixed_with_others(self):
        llm = ScriptedLLM([plan(job("agent"), job("images", "cat", 1))])
        self.assertEqual([s.mode for s in route(make_turn(llm, "list my files and show a picture of a cat"))], ["agent"])


class TestPictureCount(unittest.TestCase):
    def test_words_in_the_message_win_over_the_model(self):
        self.assertEqual(picture_count("show me two images of a cat", 4), 2)
        self.assertEqual(picture_count("show me 3 pictures of a cat", 0), 3)

    def test_model_guess_is_used_when_no_number(self):
        self.assertEqual(picture_count("pictures of a cat", 2), 2)

    def test_never_more_than_four(self):
        self.assertEqual(picture_count("show 9 pictures of a cat", 0), 4)


class TestJoinAnswers(unittest.TestCase):
    def test_answers_become_one_reply(self):
        def run(text):
            yield {"type": "thought", "text": "working"}
            yield {"type": "answer", "text": text}
            yield {"type": "done"}

        events = list(join_answers([run("first part"), run("second part")]))
        answers = [e for e in events if e["type"] == "answer"]
        self.assertEqual(len(answers), 1)
        self.assertEqual(answers[0]["text"], "first part\n\nsecond part")
        self.assertEqual([e["type"] for e in events].count("done"), 1)


if __name__ == "__main__":
    unittest.main()
