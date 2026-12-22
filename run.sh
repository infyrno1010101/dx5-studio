#!/bin/bash
set -eu
cd -- "$(dirname -- "$(readlink -f -- "$0")")"
exec .venv/bin/python studio.py
