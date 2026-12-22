#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
[[ "$(uname -m)" == x86_64 ]]
version=${1:?Provide a version such as v1.0}
[[ "$version" =~ ^v[0-9]+\.[0-9]+(\.[0-9]+)?$ ]]
mkdir -p build dist
work=$(mktemp -d "$PWD/build/appimage.XXXXXXXX")
app="$work/AppDir"
image="DX5-Studio-$version-x86_64.AppImage"
# Pin the runtime bytes. Review a new upstream checksum if continuous changes.
curl -fsSL --retry 3 -o "$work/runtime" https://github.com/AppImage/type2-runtime/releases/download/continuous/runtime-x86_64
echo "617aa77314d57c8b8e4fae9c3f0b35af7b30d5529cb69e98f64f92510ed98a46  $work/runtime" | sha256sum -c -
python -m PyInstaller --clean --noconfirm --onedir --name dx5-studio \
  --paths . --distpath "$work/dist" --workpath "$work/build" --specpath "$work" \
  --add-data "$PWD/icon.svg:." --add-data "$PWD/assets/AutoEq-in-ear.csv:assets" \
  --collect-submodules scipy._external.array_api_compat.numpy \
  --hidden-import PyQt6.QtSvg --hidden-import hid appimage/entry.py
mkdir -p "$app/usr/bin" "$app/usr/share/doc/dx5-studio"
mv "$work/dist/dx5-studio" "$app/usr/lib"
ln -s ../lib/dx5-studio "$app/usr/bin/dx5-studio"
ln -s usr/lib/dx5-studio "$app/AppRun"
cp appimage/dx5-studio.desktop "$app/"
desktop-file-validate "$app/dx5-studio.desktop"
cp icon.svg "$app/dx5-studio.svg"
ln -s dx5-studio.svg "$app/.DirIcon"
doc="$app/usr/share/doc/dx5-studio"
cp LICENSE README.md NOTICE.md assets/AutoEq-LICENSE.txt "$doc/"
python -m pip freeze > "$doc/dependencies.txt"
python - "$doc" <<'PY'
import importlib.metadata as metadata
import shutil
import sys
from pathlib import Path

for dist in metadata.distributions():
    for f in dist.files or []:
        if ".dist-info/" in str(f) and f.name.upper().startswith(("LICENSE", "COPYING", "NOTICE")):
            path = Path(sys.argv[1]) / "licenses" / f
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(dist.locate_file(f), path)
PY
mksquashfs "$app" "$work/filesystem" -all-root -comp zstd -Xcompression-level 15 -b 1M -no-progress
cat "$work/runtime" "$work/filesystem" > "$work/$image"
chmod +x "$work/$image"
mv "$work/$image" dist/
cd dist
sha256sum "$image" > "$image.sha256"
