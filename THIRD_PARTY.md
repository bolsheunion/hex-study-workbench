# Third-party software

The source checkout has no vendored runtime or third-party JavaScript. Optional readers use Pillow and pypdfium2. The separately packaged Windows x64 distribution includes the following third-party components with their original licenses. The project license applies to the project's own material.

| Component | Distribution and version | Notices within the Windows bundle |
| --- | --- | --- |
| CPython | [Python 3.15.3, Windows embeddable package](https://www.python.org/downloads/release/python-3153/) | `runtime/LICENSE.txt` |
| Pillow | [Pillow 13.0.0, Windows x64 wheel](https://pypi.org/project/pillow/13.0.0/) | `runtime/vendor/pillow-13.0.0.dist-info/licenses/` |
| pypdfium2 and PDFium | [pypdfium2 5.16.1, Windows x64 wheel](https://pypi.org/project/pypdfium2/5.16.1/) | `runtime/vendor/pypdfium2-5.16.1.dist-info/licenses/`, including BUILD_LICENSES |

The Windows distribution changes the embedded Python module search list in `python315._pth` to include the bundled dependencies and application. The vendor binaries are unmodified. The build script pins SHA-256 checksums and includes the archives' license files.

[Codex CLI](https://developers.openai.com/codex/cli/) is installed and authenticated separately by the user. No Codex program, model, key, access token, or login profile is bundled. Hex Study is an independent project.
