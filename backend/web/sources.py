"""
What kind of site is this, and is it really a different source from another site?

A careful researcher trusts a university or a government page more than a
forum post, and never counts two copies of the same text as two proofs.
"""

from backend.web.text import host_of

OFFICIAL = (
    ".gov", ".edu", ".ac.", ".mil", "who.int", "un.org", "worldbank.org", "imf.org", "arxiv.org",
    "nature.com", "science.org", "sciencedirect.com", "springer.com", "ieee.org", "acm.org",
    "pubmed", "nih.gov", "nasa.gov", "icc-cricket.com",
)
REFERENCE = ("wikipedia.org", "britannica.com", "docs.", "developer.", "github.com", "stackoverflow.com")
NEWS = ("reuters.com", "apnews.com", "bbc.", "theguardian.com", "nytimes.com", "thehindu.com", "aljazeera.com")
WEAK = (
    "reddit.com", "quora.com", "youtube.com", "youtu.be", "x.com", "twitter.com",
    "linkedin.com", "medium.com", "facebook.com", "pinterest.",
)
# Sites that copy Wikipedia count as ONE source together with it.
WIKI_COPIES = ("wikipedia.org", "wikimedia.org", "wikiwand.com", "dbpedia.org", "wikidata.org", "alchetron.com")
TWO_PART_ENDINGS = ("co.uk", "co.in", "ac.in", "ac.uk", "com.au", "gov.in", "gov.uk", "org.uk", "co.jp")

SCORES = {"official": 1.0, "reference": 0.8, "news": 0.7, "web": 0.0, "weak": -0.6}


def kind_of(url):
    host = host_of(url)
    for name, marks in (("official", OFFICIAL), ("reference", REFERENCE), ("news", NEWS), ("weak", WEAK)):
        if any(mark in host for mark in marks):
            return name
    return "web"


def site_key(url):
    """The owner of the page: 'en.wikipedia.org' and 'wikiwand.com' are both 'wikipedia'."""
    host = host_of(url)
    if any(host.endswith(copy) for copy in WIKI_COPIES):
        return "wikipedia"
    labels = host.split(".")
    keep = 3 if ".".join(labels[-2:]) in TWO_PART_ENDINGS else 2
    return ".".join(labels[-keep:])


def prefer_new_sites(hits, seen_sites):
    """Put pages from sites we have not used yet first, and weak sites last."""
    def order(hit):
        return (kind_of(hit.url) == "weak", site_key(hit.url) in seen_sites)

    return sorted(hits, key=order)
