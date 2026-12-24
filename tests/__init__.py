"""Tests never touch your real files: notes, chats and working folder go to a temporary place."""

import os
import tempfile

TEMP = tempfile.mkdtemp(prefix="keshav-tests-")
os.environ["AGENT_SUPPORT"] = os.path.join(TEMP, "support")
os.environ["AGENT_WORKSPACE"] = os.path.join(TEMP, "workspace")
os.environ.pop("MODEL_TIER", None)
os.makedirs(os.environ["AGENT_WORKSPACE"], exist_ok=True)
