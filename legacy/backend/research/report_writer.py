"""
Turning verified findings into the final, cited research report.
"""

from urllib.parse import urlparse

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


def build_methodology_block(questions, findings):
    domains = sorted(set(urlparse(f["url"]).netloc for f in findings if f["url"]))

    lines = [f"- Broke the topic into {len(questions)} sub-questions."]
    if domains:
        lines.append(f"- Opened and read {len(findings)} web page(s) across {len(domains)} domain(s): {', '.join(domains)}.")
    else:
        lines.append("- No web pages could be opened.")
    lines.append("- Each source was checked against its sub-question and kept only if it actually helped answer it (verified YES/PARTIAL).")
    return "\n".join(lines)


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
