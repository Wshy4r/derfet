#!/bin/bash
set -e

cd -- "$(dirname -- "$0")"

if ! command -v python3 >/dev/null || ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))'; then
  printf '%s\n' 'Derfet requires Python 3.11 or later.' >&2
  exit 1
fi

exec python3 app.py serve "$@"
