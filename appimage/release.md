### Native version display

DX5 Studio now shows **v1.0.3** in the lower-right corner of the main window, alongside the status message. The version is built into the AppImage and remains visible when the response graph is expanded. No separate launcher or overlay is required.

Existing libraries, photos, tunings and settings need no conversion. Close any older instance before opening the new AppImage.

The AppImage falls back to temporary extraction automatically when FUSE is unavailable or mounting is denied. Font discovery uses your desktop’s Fontconfig library to read its own configuration files. No system settings need to change.

Manage Topping DX5 II parametric EQ from a Linux desktop. Import from AutoEq or Squiglink, generate named tunings and compare them with the 1–4 keys. The library starts empty on a fresh installation.

### Run on x86-64 Linux

Download **DX5-Studio-v1.0.3-x86_64.AppImage** below. In your file manager, enable execution in the file properties and double-click the AppImage. No separate Python installation is required.

Alternatively, download both the AppImage and its checksum into the same folder and run

```bash
sha256sum -c DX5-Studio-v1.0.3-x86_64.AppImage.sha256
chmod +x DX5-Studio-v1.0.3-x86_64.AppImage
./DX5-Studio-v1.0.3-x86_64.AppImage
```

If you prefer to skip mounting, add `--appimage-extract-and-run`. Extraction requires free space in an executable temporary directory. Built on Ubuntu 22.04 for 64-bit Intel and AMD desktops. ARM builds are not included.

Close other DAC controllers, lower the volume before previewing, and export your presets before changing hardware slots. The offline library works without a DAC. Hardware control requires USB HID access as your normal user.

Independent project, unaffiliated with Topping. Source code and build instructions are included in the source archives below.
