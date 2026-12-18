"""Run the dashboard in its own window instead of a browser tab.

    python desktop.py

Starts the Dash server in the background on a free local port, then shows it in a
native window (pywebview, which uses the Mac's built-in WebKit). Closing the window
quits the app. For development keep using `python app.py` (debug mode, auto-reload).
"""
import logging
import socket
import threading
import time
import traceback
import urllib.error
import urllib.request

import webview

from app import app

TITLE = "Erasmus Expenses"


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait_until_up(url, timeout=30):
    """Wait until the server answers. An error page also counts as 'up': the window
    then shows the error instead of nothing appearing."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            urllib.request.urlopen(url, timeout=5)
            return
        except urllib.error.HTTPError:
            return  # the server runs, the page failed: show it (the error is in the log)
        except OSError:
            time.sleep(0.2)
    raise RuntimeError(f"The dashboard didn't start within {timeout} s")


def alert(message):
    """macOS alert dialog, so a failed start is visible even when launched from Finder."""
    try:
        import subprocess
        text = message.replace('"', "'")[-900:]
        subprocess.run(["osascript", "-e",
                        f'display alert "{TITLE} could not start" message "{text}"'], check=False)
    except Exception:
        pass


def set_menu_name(name):
    """macOS: show `name` instead of 'Python' in the menu bar (best effort)."""
    try:
        from Foundation import NSBundle
        bundle = NSBundle.mainBundle()
        info = bundle.localizedInfoDictionary() or bundle.infoDictionary()
        info["CFBundleName"] = name
    except Exception:
        pass


def main():
    logging.getLogger("werkzeug").setLevel(logging.ERROR)  # log errors only, not every request
    port = free_port()
    url = f"http://127.0.0.1:{port}/"
    server = threading.Thread(
        target=lambda: app.run(host="127.0.0.1", port=port, debug=False, use_reloader=False),
        daemon=True,  # stops together with the window
    )
    server.start()
    try:
        wait_until_up(url)
    except Exception:
        traceback.print_exc()
        alert(traceback.format_exc(limit=3) + "\nFull log: ~/Library/Logs/" + TITLE + ".log")
        raise
    set_menu_name(TITLE)
    webview.create_window(TITLE, url, width=1440, height=920, min_size=(900, 600))
    webview.start()


if __name__ == "__main__":
    main()
