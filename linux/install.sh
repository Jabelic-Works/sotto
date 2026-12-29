#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
base="$HOME/.local/share/sotto"
units="$HOME/.config/systemd/user"
command -v wl-paste >/dev/null
python3 -c 'import gi; gi.require_version("Gtk4LayerShell","1.0"); gi.require_version("Gtk","4.0")'
test -s "$base/model.gguf" || { echo "Missing $base/model.gguf" >&2; exit 1; }
test -x "$base/runtime/usr/bin/llama-completion" || command -v llama-completion >/dev/null
mkdir -p "$units"
install -m 644 sotto.py panel.py sotto.lua "$base/"
install -m 644 sotto.service "$units/"
systemctl --user daemon-reload
systemctl --user enable sotto.service
systemctl --user restart sotto.service
