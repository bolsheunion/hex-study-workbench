"""Start the local workbench with Python 3.10+."""
import argparse
import os
import subprocess
import sys
import webbrowser
from pathlib import Path

from workbench import __version__
from workbench.server import Server
from workbench.service import Service
from workbench.store import Store, default_path


def launch(url, window=False):
    if window and os.name == "nt":
        for suffix in ("Microsoft/Edge/Application/msedge.exe", "Google/Chrome/Application/chrome.exe"):
            for var in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
                exe = Path(os.environ.get(var, "")) / suffix
                if exe.is_absolute() and exe.is_file():
                    try:
                        subprocess.Popen([str(exe), "--app=" + url], stdin=subprocess.DEVNULL,
                                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                        return
                    except OSError:
                        continue
    webbrowser.open(url)


def main():
    parser = argparse.ArgumentParser(description="Hex Study Workbench")
    parser.add_argument("--data-dir", type=Path, default=default_path(), help="Local private profile")
    parser.add_argument("--port", type=int, default=0, help="Loopback port, default: automatic")
    parser.add_argument("--no-browser", action="store_true", help="Print link without opening it")
    parser.add_argument("--app-window", action="store_true", help="Prefer a dedicated Edge/Chrome window on Windows")
    parser.add_argument("--version", action="version", version=__version__)
    args = parser.parse_args()
    if sys.version_info < (3, 10):
        parser.error("Python 3.10+ required")
    if not 0 <= args.port <= 65535:
        parser.error("Invalid port")
    if os.name != "nt":
        os.umask(0o077)
    service = Service(Store(args.data_dir.expanduser().resolve()))
    with Server(service, args.port) as server:
        print(f"Hex Study {__version__} | Local access link (keep private)", flush=True)
        print(server.url, flush=True)
        print("Keep this window open. Ctrl+C to stop.", flush=True)
        if not args.no_browser:
            launch(server.url, args.app_window)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
