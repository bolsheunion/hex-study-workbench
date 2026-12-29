#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ -x .venv/bin/python ]; then
    exec .venv/bin/python -X utf8 run.py
fi
exec python3 -X utf8 run.py
