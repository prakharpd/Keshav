"""
Converts the OpenAI-shaped TOOLS list from backend/tools/registry.py into
Anthropic's and Gemini's own tool-schema dialects, at request time.
registry.py itself is never modified — it stays the single source of
truth for what browser_action looks like.
"""


def to_anthropic_tools(tools):
    return [
        {
            "name": t["function"]["name"],
            "description": t["function"]["description"],
            "input_schema": t["function"]["parameters"],
        }
        for t in tools
    ]


def to_gemini_tools(tools):
    return [{
        "functionDeclarations": [
            {
                "name": t["function"]["name"],
                "description": t["function"]["description"],
                "parameters": t["function"]["parameters"],
            }
            for t in tools
        ]
    }]
