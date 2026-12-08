#!/usr/bin/env bash
# Install LLiveWallpaper for the current user on Linux Mint Cinnamon (X11).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

missing=()
command -v python3 >/dev/null 2>&1 || missing+=(python3)
python3 -c 'import gi; gi.require_version("Gtk", "3.0"); from gi.repository import Gtk' >/dev/null 2>&1 \
    || missing+=(python3-gi gir1.2-gtk-3.0)
python3 -c 'from Xlib import display' >/dev/null 2>&1 || missing+=(python3-xlib)
python3 -c 'import ctypes; ctypes.CDLL("libmpv.so.2")' >/dev/null 2>&1 || missing+=(libmpv2)

if ((${#missing[@]})); then
    echo "Missing packages: ${missing[*]}"
    echo "Install them, then run this script again:"
    echo "  sudo apt install python3 python3-gi gir1.2-gtk-3.0 python3-xlib libmpv2"
    exit 1
fi

session="${XDG_SESSION_TYPE:-}"
desktop="${XDG_CURRENT_DESKTOP:-}"
if [[ "$session" != "x11" || "$desktop" != *Cinnamon* ]]; then
    echo "This program is for Linux Mint Cinnamon on the X11 session."
    echo "Current session: ${desktop:-unknown} / ${session:-unknown}"
    exit 1
fi

exec python3 "$ROOT/livewallpaper/llivewallpaper.py" install
