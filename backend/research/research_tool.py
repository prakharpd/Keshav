"""
Research mode's orchestrator: plan sub-questions, search and verify
sources for each one, write the report, and optionally add images.

The actual work for each stage lives in its own file:
  - web_search.py    finds and reads sources
  - report_writer.py turns verified findings into the final report
  - image_search.py  the optional "also fetch pictures" step
"""

from backend.tools.browser_tool import browser_close, set_research_mode
from backend.research.web_search import scout_and_harvest, MAX_SOURCES_PER_QUESTION
from backend.research.report_writer import synthesize
from backend.research.image_search import wants_images, strip_image_request, extract_image_count, fetch_images


def plan_questions(topic, ask_llm):
    prompt = (
        f"Break this research topic into exactly 3 focused sub-questions "
        f"that together give a complete picture. Each sub-question must "
        f"repeat the main subject by name, not just say 'it' or 'this'. "
        f"If the topic asks about 'the latest', 'the best', or 'the newest' "
        f"version of something, do NOT assume you already know which "
        f"specific one that is — make the FIRST sub-question ask what the "
        f"current full lineup or ranking actually is, then use the other "
        f"two sub-questions to dig into whatever that first answer turns "
        f"up. This matters because a fast-moving product line can have "
        f"more than one current entry, and guessing the wrong one means "
        f"the whole research misses the real answer. "
        f"Reply with ONLY a numbered list, one question per line, "
        f"nothing else.\n\n"
        f"Topic: {topic}"
    )
    reply = ask_llm(prompt)
    questions = []
    for line in reply.splitlines():
        line = line.strip()
        if not line:
            continue
        cleaned = line.lstrip("0123456789.)-• ").strip()
        if cleaned:
            questions.append(cleaned)
    return questions[:3] if questions else [topic]


def verify_finding(finding, ask_llm_verify):
    prompt = (
        f"Question: {finding['question']}\n\n"
        f"Source text:\n{finding['text']}\n\n"
        f"Does this source text actually help answer the question? "
        f"Reply with only one word: YES, PARTIAL, or NO."
    )
    reply = ask_llm_verify(prompt).strip().upper()
    if "YES" in reply:
        return "YES"
    if "PARTIAL" in reply:
        return "PARTIAL"
    return "NO"


def run_research(topic, ask_llm, ask_llm_verify=None, max_sources_per_question=MAX_SOURCES_PER_QUESTION):
    if ask_llm_verify is None:
        ask_llm_verify = ask_llm

    set_research_mode(True)
    try:
        clean_topic = strip_image_request(topic)
        questions = plan_questions(clean_topic, ask_llm)

        all_findings = []
        visited = set()
        for question in questions:
            findings = scout_and_harvest(clean_topic, question, visited, max_sources_per_question)
            for finding in findings:
                finding["verdict"] = verify_finding(finding, ask_llm_verify)
                all_findings.append(finding)

        report = synthesize(topic, questions, all_findings, ask_llm)

        if wants_images(topic):
            count = extract_image_count(topic)
            filenames = fetch_images(topic, ask_llm, count)
            if filenames:
                image_lines = "\n\n".join(
                    f"![{topic} image {i + 1}](/downloads/{name})"
                    for i, name in enumerate(filenames)
                )
                report = report + "\n\n" + image_lines
    finally:
        set_research_mode(False)
        browser_close()

    return report
