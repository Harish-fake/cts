#!/usr/bin/env bash
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"
if [ -d "venv" ]; then . venv/bin/activate; fi
python3 app_gui_modern.py "$@"
