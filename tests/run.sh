#!/usr/bin/env bash
# Runs Atelier tests offline with real headless Chrome.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 tests/test_atelier.py
