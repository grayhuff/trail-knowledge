#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ ! -x .venv/bin/python ]]; then
  for candidate in python3.12 python3.11 python3; do
    if command -v "$candidate" >/dev/null && "$candidate" -c 'import sys; sys.exit(sys.version_info[:2] not in ((3,11),(3,12)))'; then
      "$candidate" -m venv .venv
      break
    fi
  done
fi
if [[ ! -x .venv/bin/python ]]; then
  echo "Install Python 3.11 or 3.12 and run this launcher again."
  exit 1
fi
if ! .venv/bin/python -c 'import streamlit, llama_index.core, fastembed, qdrant_client' 2>/dev/null; then
  .venv/bin/python -m pip install -r requirements.txt
fi
.venv/bin/python scripts/setup_models.py
exec .venv/bin/python -m streamlit run app.py --server.address=127.0.0.1 --browser.serverAddress=localhost
