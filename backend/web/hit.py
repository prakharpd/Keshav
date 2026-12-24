"""
One search result, and the plain checks every engine shares.
"""


from dataclasses import dataclass

from backend.web.text import clean_ws, host_of


# Hosts that never help: search engines themselves and sites that spam results.
_BLOCKED_HOSTS = (
    "bing.com", "microsoft.com", "duckduckgo.com", "google.com", "zhihu.com",
    "baidu.com", "weibo.com", "bilibili.com", "pinterest.", "facebook.com",
    "instagram.com", "tiktok.com", "quora.com",
)


@dataclass
class Hit:
    title: str
    url: str
    snippet: str = ""
    engine: str = ""

    @property
    def host(self) -> str:
        return host_of(self.url)


def acceptable(url: str) -> bool:
    if not url.startswith(("http://", "https://")):
        return False
    host = host_of(url)
    return bool(host) and not any(bad in host for bad in _BLOCKED_HOSTS)


def clean_snippet(text: str) -> str:
    text = clean_ws(text)
    # Bing prefixes snippets with a date like "14 hours ago · " — keep it, it is useful.
    return text[:400]
