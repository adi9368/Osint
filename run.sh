#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
  python3 -m venv .venv
fi
pip install -q --upgrade pip
pip install -q -r reqs.txt
python server.py
