#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$(readlink -f -- "$0")")"
python3 -c 'import sys; sys.exit("Python 3.11 or newer is required") if sys.version_info < (3, 11) else None'
if [[ ! -x .venv/bin/python ]]; then
    python3 -m venv .venv
fi
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -c 'import studio'
apps="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$apps"
cat > "$apps/dx5-studio.desktop" <<ENTRY
[Desktop Entry]
Type=Application
Name=DX5 Studio
Comment=Manage Topping DX5 II headphone and IEM equalizer profiles
Exec="$PWD/run.sh"
Icon=$PWD/icon.svg
Categories=AudioVideo;Audio;Mixer;
Terminal=false
ENTRY
if command -v update-desktop-database >/dev/null; then
    update-desktop-database "$apps"
fi
echo "Installed DX5 Studio for the current user. Launch from Applications or run ./run.sh."
