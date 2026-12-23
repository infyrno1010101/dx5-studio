#!/usr/bin/env bash
# Cross-build on Linux with uv, LLVM, ImageMagick, bsdtar and NSIS.
set -euo pipefail
cd "$(dirname "$0")/.."
version=$(cat VERSION)
[[ $version =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]]
mkdir -p build/win dist
work=$(mktemp -d "$PWD/build/win/stage.XXXXXXXX")
app="$work/app"
mkdir -p "$app"/{assets,tuning}
zip=build/win/python.zip
if [[ ! -f $zip ]]; then
  curl -fsSL --retry 3 -o "$zip" https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip
fi
echo "4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3  $zip" | sha256sum -c -
bsdtar -xf "$zip" -C "$app" --exclude '*.exe' --exclude '*.cat'
printf 'python312.zip\n.\nLib/site-packages\n' > "$app/python312._pth"
uv pip install --python-version 3.12 --python-platform x86_64-pc-windows-msvc --only-binary :all: --target "$work/wheels" -r windows/requirements.txt
# Exclude build-host console scripts and unrelated Qt modules.
site="$app/Lib/site-packages"
mkdir -p "$site/PyQt6/Qt6/"{bin,plugins}
for pkg in "$work"/wheels/*; do
  case "${pkg##*/}" in bin|PyQt6|*.whl) continue;; esac
  mv "$pkg" "$site/"
done
qt="$work/wheels/PyQt6"
cp "$qt"/{__init__.py,sip*.pyd,Qt{Core,Gui,Widgets,Network,Svg}.pyd} "$site/PyQt6/"
cp "$qt"/Qt6/bin/Qt6{Core,Gui,Widgets,Network,Svg}.dll "$site/PyQt6/Qt6/bin/"
plugins="$site/PyQt6/Qt6/plugins"
cp -r "$qt"/Qt6/plugins/{platforms,iconengines,styles,networkinformation} "$plugins/"
mkdir -p "$plugins"/{imageformats,tls}
cp "$qt"/Qt6/plugins/imageformats/q{gif,ico,jpeg,svg,tiff,webp}.dll "$plugins/imageformats/"
cp "$qt"/Qt6/plugins/tls/qschannelbackend.dll "$plugins/tls/"
cp firmware.py app_paths.py library_transfer.py community.py iem_setup.py squig_updates.py engine.py photos.py response_plot.py squig.py storage.py studio.py tonality.py tunings.py VERSION icon.svg LICENSE README.md NOTICE.md "$app/"
cp appimage/entry.py "$app/dx5launch.py"
cp assets/AutoEq-{in-ear.csv,LICENSE.txt} "$app/assets/"
cp tuning/fitter.py "$app/tuning/"
# Keep the VC runtime beside the executable for native extension loading.
cp "$qt"/Qt6/bin/{msvcp140*,concrt140,vcruntime140*}.dll "$app/"
renderer=$(command -v magick || command -v convert)
XDG_CONFIG_HOME="$work" XDG_CACHE_HOME="$work" "$renderer" -background none -density 192 icon.svg -define icon:auto-resize=256,128,64,48,32,16 "$work/icon.ico"
printf '1 ICON "%s/icon.ico"\n' "$work" > "$work/icon.rc"
llvm-rc /no-preprocess /fo "$work/icon.res" "$work/icon.rc"
implib() {
  local name=$1
  shift
  printf '%s\n' "LIBRARY $name.dll" EXPORTS "$@" > "$work/$name.def"
  llvm-dlltool -m i386:x86-64 -d "$work/$name.def" -l "$work/$name.lib"
}
implib kernel32 ExitProcess GetCommandLineW lstrcmpW
implib shell32 CommandLineToArgvW
implib user32 MessageBoxW
implib python312 Py_Main
clang --target=x86_64-pc-windows-msvc -Os -Wall -c windows/launcher.c -o "$work/launcher.obj"
lld-link /entry:start /subsystem:windows /nodefaultlib /out:"$app/DX5 Studio.exe" "$work/launcher.obj" "$work/icon.res" "$work"/*.lib
# Uninstall only known files. Preserve the user's data and any unrelated files.
python3 - "$app" > "$work/files.nsh" <<'PY'
from pathlib import Path, PureWindowsPath
import sys
root = Path(sys.argv[1]).parent
for p in sorted((root / 'app').rglob('*'), reverse=True):
    cmd = 'RMDir' if p.is_dir() else 'Delete'
    path = str(PureWindowsPath(p.relative_to(root))).replace('$','$$')
    print(f'{cmd} "$INSTDIR\\{path}"')
print(r'RMDir "$INSTDIR\app"')
PY
output="DX5-Studio-$version-Windows-x64-Setup.exe"
makensis -V2 -DVERSION="$version" -DPAYLOAD="$app" -DOUTPUT="$work/$output" -DICON="$work/icon.ico" -DFILELIST="$work/files.nsh" windows/setup.nsi
mkdir -p dist/windows
mv "$work/$output" dist/windows/
cd dist/windows
sha256sum "$output" > "$output.sha256"
