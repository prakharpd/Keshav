"""Running a command in the working folder. Anything that is not read-only asks first."""

import re
import subprocess

from backend import config
from backend.tools.base import Result

TIMEOUT = 60
MOST_OUTPUT = 4000
READ_ONLY = re.compile(
    r"^(dir|ls|echo|type|cat|whoami|hostname|ver|tree|ipconfig|git (status|log|diff|branch)|"
    r"python --version|node --version|pip (list|show))\b[^&|;<>`$%\n]*$", re.IGNORECASE)
PRIVATE = re.compile(r"\.env|\.\.|[A-Za-z]:[\\/]|\\\\|~|browser_profile", re.IGNORECASE)


def why_ask(args, turn):
    command = (args["input"] or "").strip()
    if READ_ONLY.match(command) and not PRIVATE.search(command):
        return ""
    return f"This runs a command on your computer: {command[:300]}"


def run_command(args, turn):
    command = (args["input"] or "").strip()
    if not command:
        return Result("No command", ok=False, reply="Which command should I run?")
    try:
        done = subprocess.run(command, shell=True, cwd=str(config.WORKSPACE), capture_output=True,
                              text=True, errors="replace", timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        return Result("Timed out", ok=False, reply=f"`{command}` took more than {TIMEOUT} seconds, so I stopped it.")
    output = (done.stdout + done.stderr).strip()[:MOST_OUTPUT] or "(no output)"
    failed = f" (it failed with code {done.returncode})" if done.returncode else ""
    reply = f"Ran `{command}`{failed}:\n\n```\n{output}\n```"
    return Result(output, reply=reply, ok=not done.returncode)
