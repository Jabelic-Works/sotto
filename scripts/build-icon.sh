#!/usr/bin/env bash
set -euo pipefail

# Builds packaging/macos/AppIcon.icns from packaging/macos/AppIcon.png (1024×1024).
# Regenerate the source art first with: swiftc packaging/macos/make-icon.swift \
#   -framework AppKit -o /tmp/makeicon && (cd <repo> && /tmp/makeicon)

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
SRC="$REPO_ROOT/packaging/macos/AppIcon.png"
OUT="$REPO_ROOT/packaging/macos/AppIcon.icns"

[[ -f "$SRC" ]] || { echo "Source icon not found: $SRC" >&2; exit 1; }

ICONSET="$(mktemp -d)/AppIcon.iconset"
mkdir -p "$ICONSET"
trap 'rm -rf "$(dirname "$ICONSET")"' EXIT

# name:size pairs required by iconutil.
for entry in \
  "icon_16x16:16" "icon_16x16@2x:32" \
  "icon_32x32:32" "icon_32x32@2x:64" \
  "icon_128x128:128" "icon_128x128@2x:256" \
  "icon_256x256:256" "icon_256x256@2x:512" \
  "icon_512x512:512" "icon_512x512@2x:1024"; do
  name="${entry%:*}"
  px="${entry#*:}"
  sips -z "$px" "$px" "$SRC" --out "$ICONSET/$name.png" >/dev/null
done

iconutil -c icns "$ICONSET" -o "$OUT"
echo "$OUT"
