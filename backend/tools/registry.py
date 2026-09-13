"""
What tools the agent is allowed to call, and how to actually run them.

TOOLS is the schema handed to Ollama so the model knows what exists and
what arguments each one takes. AVAILABLE_TOOLS maps a tool name to the
real Python function the agent loop calls once the model asks for it.
"""

from backend.tools.browser_tool import browser_action

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "browser_action",
            "description": (
                "Control a real web browser to look things up, click "
                "things, type into search boxes, or download files. "
                "Actions: 'open' (needs url) loads a page; 'snapshot' "
                "lists every visible clickable/typeable element with "
                "an index number, including icon-only buttons like a "
                "popup's close (X) button; 'click' (needs index) clicks "
                "an element from the last snapshot; 'type' (needs index "
                "and text) types into an input box from the last "
                "snapshot — use this for search boxes; 'press_enter' "
                "submits whatever was just typed; 'download' (needs "
                "index) clicks a link or an image and saves the file; "
                "snapshot also lists images as '(image)' entries, so "
                "you can download a product photo or thumbnail the same "
                "way as a download link; 'read' returns "
                "the page's visible text; 'links' lists every visible link "
                "on the page together with its REAL url — use this whenever "
                "the user wants links, and copy the urls exactly as shown; "
                "'close' shuts the browser down. "
                "If a login/signup popup covers the page, snapshot first "
                "to find its close button (often shown as an icon "
                "button) and click it before doing anything else."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": [
                            "open",
                            "snapshot",
                            "click",
                            "type",
                            "press_enter",
                            "download",
                            "read",
                            "links",
                            "close",
                        ],
                        "description": "Which browser action to perform.",
                    },
                    "url": {
                        "type": "string",
                        "description": "The URL to open. Required only when action is 'open'.",
                    },
                    "index": {
                        "type": "integer",
                        "description": (
                            "The element index from the most recent snapshot. "
                            "Required only when action is 'click', 'type', or 'download'."
                        ),
                    },
                    "text": {
                        "type": "string",
                        "description": "The text to type. Required only when action is 'type'.",
                    },
                },
                "required": ["action"],
            },
        },
    },
]

# Map tool names to the actual Python function that runs them.
AVAILABLE_TOOLS = {
    "browser_action": browser_action,
}
