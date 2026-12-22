# DX5 Studio for Windows 11 x64

Run **DX5-Studio-v1.0.3-Windows-x64-Setup.exe**. Setup runs offline and adds a desktop shortcut and a Start menu entry for the current user. It includes CPython, Qt, the Visual C++ runtime libraries, USB HID support, image codecs, HTTPS support and the local EQ fitter. No Python installation, pip commands or administrator rights are needed. This build is unsigned.

Connect the DX5 II over USB and close other DAC control apps before opening DX5 Studio. Click **Refresh** if needed. The local library also works offline. Online catalogs, measurements and picture searches need an internet connection.

Close DX5 Studio before upgrading or uninstalling. Programs go under `%LOCALAPPDATA%\Programs\DX5 Studio`. Personal profiles, pictures, settings and slot backups stay under `%LOCALAPPDATA%\DX5 Studio`. Uninstall from **Settings → Apps → Installed apps**. To back up your library, close the app and copy the entire data folder.

## Build on Linux

Use Bash, Python 3, uv, LLVM/Clang with lld, ImageMagick with SVG support, curl, bsdtar and NSIS 3 with Unicode support. Run `./windows/build.sh` from the repository. The build fetches the x64 embeddable Python runtime and Windows wheels, stages the listed application sources, compiles the GUI launcher and writes an installer and SHA-256 file to `dist/windows/`.

For an offline check after installing on Windows, use PowerShell.

```powershell
$exe = "$env:LOCALAPPDATA\Programs\DX5 Studio\app\DX5 Studio.exe"
$test = Start-Process -FilePath $exe -ArgumentList '--self-test' -Wait -PassThru
if ($test.ExitCode -ne 0) { throw "DX5 Studio self-test failed" }
```

The self-test uses synthetic data and makes no DAC changes. Test hardware separately on Windows before relying on slot writes.
