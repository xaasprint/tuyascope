#!/bin/sh
# TuyaScope starten – bevorzugt aus .venv, sonst aus .deps (pip --target).
set -e
cd "$(dirname "$0")"
if [ -x .venv/bin/python ] && .venv/bin/python -c "import PyQt5, tinytuya" >/dev/null 2>&1; then
    exec .venv/bin/python -m tuyascope.app "$@"
fi
if [ -x .venv/bin/python ]; then
    echo "Hinweis: .venv ist unvollständig – benutze .deps." >&2
fi
if [ ! -d .deps ]; then
    echo "Abhängigkeiten fehlen. Siehe README.md (Installation)." >&2
    exit 1
fi
PYTHONPATH=.:.deps exec python3 -m tuyascope.app "$@"
