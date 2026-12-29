"""Loopback-only fixture for navigation.cjs. Never opens a real user profile."""
import sys
import tempfile
import threading
from pathlib import Path

from test_tasks import Gate
from workbench.server import Server
from workbench.service import Service
from workbench.store import Store, seed


def main():
    with tempfile.TemporaryDirectory() as temp:
        gate = Gate()
        db = Store(Path(temp))
        db.install(dict(seed("demo.json"), title="第二门测试课"))
        with Server(Service(db, gate)) as server:
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            print(server.url, flush=True)
            try:
                for line in sys.stdin:
                    if line.strip() == "reply":
                        gate.release.set()
                    else:
                        break
            finally:
                gate.release.set()
                server.shutdown()
                worker.join()


if __name__ == "__main__":
    main()
