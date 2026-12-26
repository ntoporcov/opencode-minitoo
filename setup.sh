#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ $(uname -s) != Darwin ]]; then echo 'MiniToo requires macOS.' >&2; exit 1; fi
for tool in swiftc python3 node npm; do
  command -v "$tool" >/dev/null || { echo "Missing $tool" >&2; exit 1; }
done
python3 -m venv .venv
.venv/bin/python -m pip install --disable-pip-version-check -r requirements.txt
swiftc MiniTooTransport.swift -o send
npm ci --ignore-scripts --no-audit --no-fund
if command -v opencode >/dev/null; then
  command -v opencode > .cli
else
  echo 'Install OpenCode v2 on PATH before enabling the plugin.' >&2
fi
echo 'Add the following directory to the plugins array in your OpenCode config:'
node -p 'JSON.stringify(process.cwd())'
