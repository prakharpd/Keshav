"""
Run a plan. Each job in the plan goes to its own flow:

    chat      answer from the model's own knowledge
    lookup    search the web, read pages, answer with sources
    research  plan, search many sources, check them, write a cited report
    images    download real pictures
    shop      read real prices from a store page
    weather   real forecast from a weather API
    agent     free-form tool loop (files, shell, screenshots, clicking)

When the plan has several jobs, their answers are joined into ONE reply.
"""

from dataclasses import replace

from backend.agent.chat_flow import run_chat
from backend.agent.common import answer, done, thought
from backend.agent.lookup import run_lookup
from backend.agent.picture_flow import run_images
from backend.agent.react import ReactRun
from backend.agent.research import run_research
from backend.agent.shop_flow import run_shop
from backend.agent.weather_flow import run_weather

PLAN_TEXT = {
    "lookup": "This needs the web. I will search and read pages.",
    "research": "Deep research: I will plan questions, read many sources and check them against each other.",
    "images": "You want pictures. I will find and download them.",
    "shop": "Shopping search: I will read the store page.",
    "weather": "Weather: I will get a real forecast.",
    "agent": "This is a job on your computer. I will use tools step by step.",
}


def run_plan(turn, steps, keep):
    """`keep(react_run)` remembers a paused tool loop so the user can approve it later."""
    if len(steps) == 1:
        yield from run_step(turn, steps[0], keep)
        return
    jobs = " | ".join(f"{n}. {step.ask or step.query}" for n, step in enumerate(steps, 1))
    yield thought(f"I read this as {len(steps)} jobs: {jobs}")
    runs = (run_step(replace(turn, message=step.ask or turn.message), step, keep) for step in steps)
    yield from join_answers(runs)


def join_answers(runs):
    """Pass every progress event through, but turn all the answers into one reply."""
    parts = []
    for run in runs:
        for event in run:
            if event["type"] == "answer":
                parts.append(event["text"])
            elif event["type"] != "done":
                yield event
    yield answer("\n\n".join(parts))
    yield done()


def run_step(turn, step, keep):
    if step.mode in PLAN_TEXT:
        yield thought(PLAN_TEXT[step.mode])
    if step.mode == "lookup":
        yield from run_lookup(turn, step.query, step.url)
    elif step.mode == "research":
        yield from run_research(turn, step.query)
    elif step.mode == "images":
        yield from run_images(turn, step.query, step.count)
    elif step.mode == "shop":
        if not (yield from run_shop(turn, step.store, step.query)):
            yield from run_lookup(turn, step.query)
    elif step.mode == "weather":
        if not (yield from run_weather(turn, step.query)):
            yield thought("No weather data for that place. Searching the web instead.")
            yield from run_lookup(turn, f"weather {step.query}")
    elif step.mode == "agent":
        react = ReactRun(turn)
        keep(react)
        yield from react.run()
    else:
        yield from run_chat(turn)
