#!/bin/zsh
cd -- "${0:A:h}" || exit 1
exec .venv/bin/python local_app.py --open --port 0
