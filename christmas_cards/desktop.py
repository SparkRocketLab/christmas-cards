"""Native window for the local address book."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from werkzeug.serving import BaseWSGIServer, make_server

from christmas_cards.database import desktop_database_url, sqlite_file, user_data_dir
from christmas_cards.web import create_app

WINDOW_TITLE = "Christmas Cards"
LOCK_NAME = "christmas-cards.lock"
READY_TIMEOUT = 10.0


class LocalServer:
    def __init__(self, httpd: BaseWSGIServer, thread: threading.Thread) -> None:
        self._httpd = httpd
        self._thread = thread

    @property
    def Port(self) -> int:
        return int(self._httpd.server_port)

    def stop(self) -> None:
        self._httpd.shutdown()
        self._thread.join(timeout=5)


class InstanceLock:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._handle = None

    def acquire(self) -> bool:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        handle = open(self.path, "a+", encoding="utf-8")
        try:
            _lock_handle(handle)
        except OSError:
            handle.close()
            return False
        handle.seek(0)
        handle.truncate()
        handle.write(str(os.getpid()))
        handle.flush()
        self._handle = handle
        return True

    def release(self) -> None:
        handle = self._handle
        if handle is None:
            return
        try:
            _unlock_handle(handle)
        finally:
            handle.close()
            self._handle = None


def prepare_desktop_environment() -> str:
    url = desktop_database_url()
    os.environ["CARDS_DATABASE_URL"] = url
    user_data_dir().mkdir(parents=True, exist_ok=True)
    destination = sqlite_file(url)
    if destination is not None:
        destination.parent.mkdir(parents=True, exist_ok=True)
    return url


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        sock.listen(1)
        return int(sock.getsockname()[1])


def start_local_server(database_url: str, port: int) -> LocalServer:
    app = create_app(database_url)
    httpd = make_server("127.0.0.1", port, app, threaded=True)
    thread = threading.Thread(target=httpd.serve_forever, name="christmas-cards-server", daemon=True)
    thread.start()
    return LocalServer(httpd, thread)


def wait_for_server(url: str, timeout: float = READY_TIMEOUT) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=0.5) as response:
                if 200 <= response.status < 500:
                    return
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
            time.sleep(0.05)
    raise RuntimeError(f"Christmas Cards did not start at {url}.")


def activate_existing_window() -> None:
    if sys.platform == "darwin":
        _run_quietly(["osascript", "-e", f'tell application "{WINDOW_TITLE}" to activate'])
        return
    if sys.platform == "win32":
        import ctypes

        handle = ctypes.windll.user32.FindWindowW(None, WINDOW_TITLE)
        if handle:
            ctypes.windll.user32.ShowWindow(handle, 9)
            ctypes.windll.user32.SetForegroundWindow(handle)
        return
    _run_quietly(["wmctrl", "-a", WINDOW_TITLE])


def _run_quietly(command: list[str]) -> None:
    try:
        subprocess.run(
            command,
            check=False,
            timeout=3,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.TimeoutExpired):
        return


def smoke_check() -> int:
    database_url = prepare_desktop_environment()
    port = free_port()
    server = start_local_server(database_url, port)
    try:
        page = f"http://127.0.0.1:{server.Port}/"
        wait_for_server(page)
        destination = sqlite_file(database_url)
        if destination is None or not destination.is_file():
            raise RuntimeError("Christmas Cards did not create the address book.")
        return 0
    finally:
        server.stop()


def main(argv: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if argv is None else argv
    if "--smoke" in arguments:
        return smoke_check()
    database_url = prepare_desktop_environment()
    lock = InstanceLock(user_data_dir() / LOCK_NAME)
    if not lock.acquire():
        activate_existing_window()
        return 0
    server = None
    try:
        port = free_port()
        server = start_local_server(database_url, port)
        page = f"http://127.0.0.1:{server.Port}/"
        wait_for_server(page)
        import webview

        webview.settings["ALLOW_DOWNLOADS"] = True
        webview.create_window(WINDOW_TITLE, page, width=1100, height=800, min_size=(800, 600))
        webview.start()
        return 0
    finally:
        if server is not None:
            server.stop()
        lock.release()


def _lock_handle(handle) -> None:
    if sys.platform == "win32":
        import msvcrt

        handle.seek(0)
        if handle.read(1) == "":
            handle.write("0")
            handle.flush()
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        return
    import fcntl

    fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


def _unlock_handle(handle) -> None:
    if sys.platform == "win32":
        import msvcrt

        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        return
    import fcntl

    fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


if __name__ == "__main__":
    raise SystemExit(main())
