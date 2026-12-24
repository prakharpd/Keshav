"""
Starting Chromium with a saved profile, so logins and cookies stay between runs.
"""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# BROWSER_PROFILE_DIR lets a test use a throwaway profile
PROFILE_DIR = os.environ.get("BROWSER_PROFILE_DIR") or str(ROOT / "support" / "browser_profile")

# Playwright's own Chromium first, then installed Chrome, then Edge.
CHOICES = ({}, {"channel": "chrome"}, {"channel": "msedge"})


def launch_chromium(playwright, headless, viewport):
    os.makedirs(PROFILE_DIR, exist_ok=True)
    last_error = None
    for extra in CHOICES:
        try:
            return playwright.chromium.launch_persistent_context(
                PROFILE_DIR,
                headless=headless,
                viewport=dict(viewport),
                args=["--disable-blink-features=AutomationControlled"],
                **extra,
            )
        except Exception as error:
            last_error = error
            print(f"[browser] launch failed {extra or 'bundled'}: {error}", flush=True)
    raise last_error
