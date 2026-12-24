"""
Decide what to do with a message. The answer is a short plan: a list of
jobs (usually one). Examples:

    "who won the 2023 world cup"              -> [lookup]
    "tell me about the Taj Mahal and show 2 pictures" -> [lookup, images]

The model makes the plan (router_model.py). Plain rules then fix mistakes
(router_rules.py), so every model, even a tiny one, ends with a sane plan.
"""

from backend.agent.common import Route, urls_in
from backend.agent.router_model import plan_with_model
from backend.agent.router_prompt import MODES
from backend.agent.router_query import clean_query, comes_from_message
from backend.agent.router_rules import add_missing_steps, fallback, fix_mode, fix_query
from backend.agent.router_words import GREETING, IMAGE_WORDS


def route(turn, forced_mode=""):
    """Returns a list of Route. Never empty."""
    message = turn.message.strip()
    links = urls_in(message)
    if links:
        return [Route("lookup", clean_query(message), url=links[0], how="web address given")]
    if forced_mode in MODES:
        steps = plan_with_model(turn)
        query = steps[0].query if steps else ""
        if not query or not comes_from_message(query, turn):
            query = clean_query(message)
        return [Route(forced_mode, query, how="chosen in the UI")]
    if GREETING.match(message):
        return [Route("chat", how="greeting")]

    steps = plan_with_model(turn)
    if steps is None:
        steps = [fallback(message)]
    for step in steps:
        fix_mode(step, message)
        fix_query(step, turn)
    steps = add_missing_steps(steps, message)
    tidy_asks(steps)
    return one_job_if_computer(steps)


def tidy_asks(steps):
    """In a plan with several jobs, a job's sentence must not carry the other job's words."""
    for step in steps if len(steps) > 1 else []:
        if step.mode != "images" and IMAGE_WORDS.search(step.ask):
            step.ask = f"Tell me about {step.query}." if step.query else ""


def one_job_if_computer(steps):
    """A computer job is a free-form tool loop. It cannot share a reply with other jobs."""
    for step in steps:
        if step.mode == "agent":
            return [step]
    return steps
