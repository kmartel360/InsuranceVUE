#!/usr/bin/env bash
# Launch Android Studio (Windows) with the android/ project directory via WSL interop.
# Works only when running inside WSL2 — wslpath and the .exe binary must both be accessible.
set -euo pipefail

STUDIO="/mnt/c/Program Files/Android/Android Studio/bin/studio64.exe"

if [[ ! -x "$STUDIO" ]]; then
  echo "ERROR: Android Studio not found at: $STUDIO"
  echo "Update the STUDIO path in open-android-studio.sh to match your installation."
  exit 1
fi

ANDROID_WIN_PATH=$(wslpath -w "$(cd "$(dirname "$0")" && pwd)/android")
echo "Opening Android Studio at: $ANDROID_WIN_PATH"
"$STUDIO" "$ANDROID_WIN_PATH" &
