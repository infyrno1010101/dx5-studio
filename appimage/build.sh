#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
[[ "$(uname -m)" == x86_64 ]]
version=${1:?Provide a version such as v1.0}
[[ "$version" =~ ^v[0-9]+\.[0-9]+(\.[0-9]+)?$ ]]
if [[ "$version" != "$(cat VERSION)" ]]; then
  echo "Release tag must match VERSION" >&2
  exit 1
fi
mkdir -p build dist
work=$(mktemp -d "$PWD/build/appimage.XXXXXXXX")
app="$work/AppDir"
image="DX5-Studio-$version-x86_64.AppImage"
# Verify upstream bytes before changing the embedded one-byte extraction policy.
curl -fsSL --retry 3 -o "$work/runtime" https://github.com/VHSgunzo/uruntime/releases/download/v0.8.5/uruntime-appimage-squashfs-lite-x86_64
echo "95fcae18298788ee08e8fc29c4e33ac85dcd2b01fb631dda33d60b8ab8e5b4a5  $work/runtime" | sha256sum -c -
# Mount where possible, otherwise extract and run regardless of image size.
sed -i 's/URUNTIME_EXTRACT=3/URUNTIME_EXTRACT=2/' "$work/runtime"
grep -aq 'URUNTIME_EXTRACT=2' "$work/runtime"
python -m PyInstaller --clean --noconfirm --onedir --name dx5-studio \
  --paths . --distpath "$work/dist" --workpath "$work/build" --specpath "$work" \
  --add-data "$PWD/VERSION:." \
  --add-data "$PWD/icon.svg:." --add-data "$PWD/assets/AutoEq-in-ear.csv:assets" \
  --collect-submodules scipy._external.array_api_compat.numpy \
  --hidden-import PyQt6.QtSvg --hidden-import hid appimage/entry.py
mkdir -p "$app/usr/bin" "$app/usr/share/doc/dx5-studio"
mv "$work/dist/dx5-studio" "$app/usr/lib"
# The fontconfig parser must match the desktop's /etc/fonts configuration.
find "$app/usr/lib/_internal" -name 'libfontconfig.so*' -exec mv -t "$work" -- {} +
ln -s ../lib/dx5-studio "$app/usr/bin/dx5-studio"
ln -s usr/lib/dx5-studio "$app/AppRun"
cp appimage/dx5-studio.desktop "$app/"
desktop-file-validate "$app/dx5-studio.desktop"
cp icon.svg "$app/dx5-studio.svg"
ln -s dx5-studio.svg "$app/.DirIcon"
doc="$app/usr/share/doc/dx5-studio"
cp LICENSE README.md NOTICE.md appimage/uruntime-LICENSE.txt assets/AutoEq-LICENSE.txt "$doc/"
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
