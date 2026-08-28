import re
from urllib.parse import quote_plus, urlparse
from browser_tool import browser_action, browser_links, browser_read, browser_close, set_research_mode

IMAGE_KEYWORDS = ["image", "images", "picture", "pictures", "photo", "photos", "pic", "pics"]
NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}
BAD_ALT_STARTERS = ["why", "does", "is", "when", "how", "what", "who", "are", "did"]

MAX_SOURCES_PER_QUESTION = 3
SOURCE_TEXT_LIMIT = 1500
MIN_PAGE_TEXT_LENGTH = 50
IMAGE_SKIP_COUNT = 3
MAX_IMAGES = 4
DEFAULT_IMAGE_COUNT = 2


def wants_images(topic):
    lowered = topic.lower()
    return any(word in lowered for word in IMAGE_KEYWORDS)


def strip_image_request(topic):
    """Remove sentences mentioning images, so search queries for the actual
    research questions aren't polluted with 'show me images' phrasing
    (which drags in image galleries instead of analysis content)."""
    sentences = re.split(r"(?<=[.!?])\s+", topic)
    kept = [s for s in sentences if not any(k in s.lower() for k in IMAGE_KEYWORDS)]
    cleaned = " ".join(kept).strip()
    return cleaned if cleaned else topic


def extract_image_count(topic):
    """Pick how many images the user asked for. Only trusts short (1-2
    digit) numbers as a count, so things like a year ("2020") don't get
    misread as "give me 2020 images"."""
    lowered = topic.lower()
    for word in lowered.split():
        if word.isdigit() and len(word) <= 2:
            return min(int(word), MAX_IMAGES)
        if word in NUMBER_WORDS:
            return NUMBER_WORDS[word]
    return DEFAULT_IMAGE_COUNT


def build_image_query(topic, ask_llm):
    prompt = (
        "Turn this request into a short image search query. "
        "Reply with ONLY the search query, 3 to 6 words, nothing else. "
        "Keep the exact subject name. If the request mentions manga, "
        "include the word 'manga panel' in the query.\n\n"
        f"Request: {topic}"
    )
    reply = ask_llm(prompt).strip().strip('"')
    return reply if reply else topic


def looks_like_blog_thumbnail(alt_text):
    words = alt_text.lower().split()
    if not words:
        return True
    return words[0] in BAD_ALT_STARTERS


def fetch_images(topic, ask_llm, count=DEFAULT_IMAGE_COUNT):
    query = build_image_query(topic, ask_llm)
    downloaded = []

    open_result = browser_action("open", url=f"https://www.bing.com/images/search?q={quote_plus(query)}")
    if open_result.startswith("Error"):
        return downloaded

    snapshot_text = browser_action("snapshot")
    candidates = []
    for line in snapshot_text.splitlines():
        match = re.match(r"\[(\d+)\]\s+img\s+\"(.*)\"", line)
        if match:
            index = int(match.group(1))
            alt_text = match.group(2)
            candidates.append((index, alt_text))

    candidates = candidates[IMAGE_SKIP_COUNT:]
    candidates = [c for c in candidates if not looks_like_blog_thumbnail(c[1])]

    for index, alt_text in candidates:
        if len(downloaded) >= count:
            break
        result = browser_action("download", index=index)
        marker = "Exact filename to use in markdown: "
        if result.startswith("Downloaded") and marker in result:
            filename = result.split(marker, 1)[1].strip()
            if filename not in downloaded:
                downloaded.append(filename)

    return downloaded


def search_web(query):
    """Search DuckDuckGo first. If it's blocked or returns nothing, fall
    back to Bing so research mode still works on networks where
    DuckDuckGo is unreachable."""
    ddg_url = f"https://html.duckduckgo.com/html/?q={quote_plus(query)}"
    result = browser_action("open", url=ddg_url)
    if not result.startswith("Error"):
        links = browser_links()
        if links:
            return links

    bing_url = f"https://www.bing.com/search?q={quote_plus(query)}"
    result = browser_action("open", url=bing_url)
    if result.startswith("Error"):
        return []
    return browser_links()


def plan_questions(topic, ask_llm):
    prompt = (
        f"Break this research topic into exactly 3 focused sub-questions "
        f"that together give a complete picture. Each sub-question must "
        f"repeat the main subject by name, not just say 'it' or 'this'. "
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


BLOCK_MARKERS = [
    "just a moment",
    "checking your browser",
    "verify you are human",
    "enable javascript",
    "access denied",
    "are you a robot",
    "one moment, please",
]


def looks_blocked(text):
    lowered = text.lower()
    return any(marker in lowered for marker in BLOCK_MARKERS)


def scout_and_harvest(topic, question, visited, max_sources=MAX_SOURCES_PER_QUESTION):
    findings = []
    links = search_web(f"{topic} {question}")

    collected = 0
    for link in links:
        if collected >= max_sources:
            break
        url = link["url"]
        if "duckduckgo" in url or "bing.com" in url:
            continue
        if url in visited:
            continue
        visited.add(url)
        open_result = browser_action("open", url=url)
        if open_result.startswith("Error"):
            continue
        text = browser_read()
        if text and len(text.strip()) > MIN_PAGE_TEXT_LENGTH and not looks_blocked(text):
            findings.append({
                "question": question,
                "url": url,
                "title": link["text"],
                "text": text[:SOURCE_TEXT_LIMIT],
            })
            collected += 1

    return findings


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


def build_methodology_block(questions, findings):
    domains = sorted(set(urlparse(f["url"]).netloc for f in findings if f["url"]))

    lines = [f"- Broke the topic into {len(questions)} sub-questions."]
    if domains:
        lines.append(f"- Opened and read {len(findings)} web page(s) across {len(domains)} domain(s): {', '.join(domains)}.")
    else:
        lines.append("- No web pages could be opened.")
    lines.append("- Each source was checked against its sub-question and kept only if it actually helped answer it (verified YES/PARTIAL).")
    return "\n".join(lines)


KNOWN_LABELS = {
    "doi.org": "DOI",
    "wikipedia.org": "Wikipedia",
    "britannica.org": "Britannica",
    "britannica.com": "Britannica",
    "ncbi.nlm.nih.gov": "PubMed",
    "pubmed.ncbi.nlm.nih.gov": "PubMed",
    "scholar.google.com": "Google Scholar",
    "nature.com": "Nature",
    "sciencedirect.com": "ScienceDirect",
}


def label_for_url(url):
    domain = urlparse(url).netloc.lower()
    if domain.startswith("www."):
        domain = domain[4:]
    for known_domain, label in KNOWN_LABELS.items():
        if known_domain in domain:
            return label
    parts = domain.split(".")
    name = parts[-2] if len(parts) >= 2 else domain
    return name.capitalize() if name else domain


def linkify_citations(text, urls):
    for url in sorted(set(urls), key=len, reverse=True):
        label = label_for_url(url)
        text = text.replace(f"({url})", f"[{label}]({url})")
    return text


def build_references_block(supported):
    seen = []
    for f in supported:
        if f["url"] and f["url"] not in seen:
            seen.append(f["url"])
    if not seen:
        return "No verified sources to list."
    return "\n".join(f"- [{label_for_url(url)}]({url})" for url in seen)


def synthesize(topic, questions, findings, ask_llm):
    supported = [f for f in findings if f["verdict"] in ("YES", "PARTIAL")]

    if not findings:
        status = "FAILURE"
    elif len(supported) >= len(questions):
        status = "SUCCESS"
    elif supported:
        status = "PARTIAL"
    else:
        status = "FAILURE"

    if not supported:
        if findings:
            return (
                f"# Research Report: {topic}\n\nStatus: {status}\n\n"
                f"I opened {len(findings)} page(s) but none of them actually "
                f"answered the sub-questions. Try a more specific topic or "
                f"run research again."
            )
        return f"# Research Report: {topic}\n\nStatus: {status}\n\nNo pages could be opened for this topic. Check your internet connection."

    source_block = ""
    for f in supported:
        source_block += f"\n\n[SOURCE] [Question: {f['question']}]\nSource: {f['url']}\n{f['text']}"

    methodology_block = build_methodology_block(questions, findings)
    references_block = build_references_block(supported)

    prompt = (
        f"Write a research report on: {topic}\n\n"
        f"Structure it into EXACTLY these sections, each starting with a "
        f"'## N. Title' heading:\n"
        f"1. Abstract — a short paragraph covering the problem, what was found, and the main takeaway.\n"
        f"2. Introduction — the current understanding and the gap or question this report addresses.\n"
        f"3. Literature Review — summarize what the sources say, grouped by sub-question.\n"
        f"4. Methodology — use exactly this text, do not change or add to it:\n{methodology_block}\n"
        f"5. Results — the concrete facts found, no opinions or interpretation.\n"
        f"6. Discussion — interpret the results, connect them back to the sub-questions, note any "
        f"disagreements between sources.\n"
        f"7. Limitations — be honest about what could not be confirmed, and note any sources that "
        f"were blocked or unavailable.\n"
        f"8. Conclusion — the main takeaway in 2-3 sentences.\n\n"
        f"In sections 1, 2, 3, 5, 6, 7, 8, cite each claim taken from a source as a plain URL in "
        f"parentheses, like (https://example.com) — do NOT use markdown link syntax like [text](url). "
        f"Do NOT write a References or Sources section, that is added separately afterward. "
        f"If the topic mentions images or pictures, ignore that part entirely — images are handled "
        f"separately by the system.\n\n"
        f"Sub-questions:\n" + "\n".join(f"- {q}" for q in questions) +
        f"\n\nSource material:{source_block}"
    )
    report = ask_llm(prompt)
    report = linkify_citations(report, [f["url"] for f in supported if f["url"]])
    return (
        f"# Research Report: {topic}\n\nStatus: {status}\n\n{report}"
        f"\n\n## 9. References\n\n{references_block}"
    )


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