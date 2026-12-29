"""Build an allowlisted Windows x64 release from vendor archives with pinned digests."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import pathlib
import tempfile
import urllib.request
import zipfile

Path = pathlib.Path
ROOT = Path(__file__).resolve().parent.parent
PYTHON = "python-3.15.3-embed-amd64.zip"
ARCHIVES = {
    PYTHON: "7a81e95e5d28752c0a22b3eb6511738ce22749c78d58785bcd41678477b1be50",
    "pillow-13.0.0-cp315-cp315-win_amd64.whl":
        "d4737f50d23ddd11d6685faacbb9252887dde0bc7997127757247983d74399d6",
    "pypdfium2-5.16.1-py3-none-win_amd64.whl":
        "90e3484ee3eec10daddf2d1509e7d7bd06e845437b76941e870720633df13391",
}
FILES = (
    "README.md", "LICENSE", "THIRD_PARTY.md", "run.py", "start.cmd", "requirements.txt",
    "examples/demo.json", "examples/questions.json", "examples/echoes.md",
    "workbench/__init__.py", "workbench/codex.py", "workbench/model.py", "workbench/materials.py",
    "workbench/records.py", "workbench/store.py", "workbench/service.py", "workbench/server.py", "workbench/tasks.py",
    "web/index.html", "web/logo.svg", "web/app.js", "web/library.js", "web/practice.js",
    "web/map.js", "web/shared.js", "web/workspace.js", "web/style.css",
    "docs/guide.md", "docs/architecture.md", "docs/preview.svg", "docs/verification.md",
)


def fetch(name, cache):
    item = cache / name
    if item.exists():
        raw = item.read_bytes()
    else:
        if name == PYTHON:
            url = "https://www.python.org/ftp/python/3.15.3/" + name
        else:
            package, version = name.split("-")[:2]
            with urllib.request.urlopen(f"https://pypi.org/pypi/{package}/{version}/json", timeout=30) as reply:
                data = json.load(reply)
            url = next(f["url"] for f in data["urls"] if f["filename"] == name)
            if not url.startswith("https://files.pythonhosted.org/"):
                raise RuntimeError("Unexpected wheel origin")
        print("Fetching", name)
        with urllib.request.urlopen(url, timeout=120) as reply:
            raw = reply.read()
    if hashlib.sha256(raw).hexdigest() != ARCHIVES[name]:
        raise RuntimeError("Unexpected SHA-256 for " + name)
    if not item.exists():
        item.write_bytes(raw)
    return raw


def build(cache, target):
    cache.mkdir(parents=True, exist_ok=True)
    target.parent.mkdir(parents=True, exist_ok=True)
    archives = {name: fetch(name, cache) for name in ARCHIVES}
    with tempfile.TemporaryDirectory(dir=target.parent) as work:
        temp = Path(work) / "bundle.zip"
        with zipfile.ZipFile(temp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=7) as out:
            def put(name, payload):
                info = zipfile.ZipInfo("HexStudy/" + name, (2026, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.create_system = 0
                info.external_attr = 32
                out.writestr(info, payload)
            for name in FILES:
                raw = (ROOT / name).read_bytes().replace(b"\r\n", b"\n")
                if name.endswith(".cmd"):
                    raw = raw.replace(b"\n", b"\r\n")
                put(name, raw)
            for name, raw in archives.items():
                prefix = "runtime/" if name == PYTHON else "runtime/vendor/"
                with zipfile.ZipFile(io.BytesIO(raw)) as src:
                    for part in sorted(src.namelist()):
                        if part.endswith("/"):
                            continue
                        if ".." in Path(part).parts or part.startswith("/") or "\\" in part:
                            raise RuntimeError("Unexpected archive member")
                        data = src.read(part)
                        if name == PYTHON and part == "python315._pth":
                            data = b"python315.zip\r\n.\r\nvendor\r\n..\r\n"
                        put(prefix + part, data)
        if target.exists() and target.read_bytes() != temp.read_bytes():
            raise FileExistsError("Choose a fresh output name for the new release")
        if not target.exists():
            temp.replace(target)
    print(hashlib.sha256(target.read_bytes()).hexdigest(), target.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, default=ROOT / "build" / "vendor")
    parser.add_argument("--output", type=Path, default=ROOT / "dist" / "HexStudy-Windows-x64.zip")
    args = parser.parse_args()
    build(args.cache, args.output)
