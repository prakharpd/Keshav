"""Screen/GUI tools: active window title + a desktop screenshot saved to disk."""

from __future__ import annotations

import ctypes
import subprocess
import sys
from datetime import datetime

from backend.agent import config


def read_active_window() -> str:
    if sys.platform != "win32":
        return "Error: read_active_window is only implemented on Windows"
    user32 = ctypes.windll.user32
    hwnd = user32.GetForegroundWindow()
    length = user32.GetWindowTextLengthW(hwnd) + 1
    buf = ctypes.create_unicode_buffer(length)
    user32.GetWindowTextW(hwnd, buf, length)
    title = buf.value.strip()
    return f"Active window: {title or '(untitled)'}"


def take_screenshot() -> str:
    folder = config.SCREENSHOT_DIR
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"shot_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"

    if sys.platform != "win32":
        return "Error: take_screenshot is only implemented on Windows"

    # 1.7B cannot see pixels. We still save the file so the user can open it.
    script = (
        "Add-Type -AssemblyName System.Windows.Forms; "
        "Add-Type -AssemblyName System.Drawing; "
        "$b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds; "
        "$bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height; "
        "$g = [System.Drawing.Graphics]::FromImage($bmp); "
        "$g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size); "
        f"$bmp.Save('{str(path).replace(chr(39), '')}'); "
        "$g.Dispose(); $bmp.Dispose()"
    )
    try:
        completed = subprocess.run(
            ["powershell", "-NoProfile", "-Command", script],
            capture_output=True,
            text=True,
            timeout=20,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"Error: {exc}"
    if completed.returncode != 0 or not path.exists():
        err = (completed.stderr or completed.stdout or "screenshot failed").strip()
        return f"Error: {err[:300]}"
    return f"Saved screenshot to {path}. The local text model cannot see the pixels — describe what you need from the file path instead."
