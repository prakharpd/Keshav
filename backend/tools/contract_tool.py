RISK_RULES = {
    "Auto-Renewal": ["auto-renew", "automatically renew", "automatic renewal"],
    "No Refund": ["non-refundable", "no refund", "all sales are final"],
    "Unlimited Liability": ["unlimited liability", "no limitation of liability"],
    "Exclusivity": ["exclusive rights", "sole and exclusive"],
    "Early Termination Penalty": ["early termination fee", "termination penalty"],
    "One-Sided Indemnity": ["indemnify and hold harmless", "shall indemnify"],
    "Non-Compete": ["non-compete", "not compete with"],
    "Confidentiality Lock-in": ["perpetual confidentiality", "indefinitely confidential"],
}


def contract_check(text):
    lower_text = text.lower()
    findings = []

    for category, phrases in RISK_RULES.items():
        for phrase in phrases:
            index = lower_text.find(phrase)
            if index != -1:
                start = max(0, index - 60)
                end = min(len(text), index + 60)
                snippet = text[start:end].strip()
                findings.append(f"[{category}] ...{snippet}...")
                break

    if not findings:
        return "No common risky clauses found by this basic scan. Still recommend a professional review for important contracts."

    result = f"Found {len(findings)} potential risk area(s):\n\n"
    result += "\n\n".join(findings)
    result += "\n\nThis is a basic keyword scan, not legal advice."
    return result