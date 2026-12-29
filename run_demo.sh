#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [ -x .venv/bin/python ]; then PY=.venv/bin/python; else PY="${PYTHON:-python3}"; fi
"$PY" scripts/make_samples.py
"$PY" -m testreport run --input sample_inputs --spec specs/spec_limits.yaml --out output --lang zh,en
