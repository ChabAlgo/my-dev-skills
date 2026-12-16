#!/usr/bin/env sh
set -eu
exec python3 -X utf8 -B "$(dirname "$0")/install.py" "$@"
