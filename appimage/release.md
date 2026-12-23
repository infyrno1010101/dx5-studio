## What's active on the DX5 II

The header shows the last EQ state read from the DAC while you browse. **Slot** identifies a saved preset. **Temporary EQ** identifies a preview. When exactly one library tuning matches, the header shows its device and tuning name. These names identify the EQ profile, not the headphones physically plugged into the DAC.

- Green checks mark the matching tuning. Orange highlights a different selection you're viewing. Choose **Apply to DX5 II** to use it.
- **PEQ OFF** means correction is bypassed. **Offline** means the app can't confirm the DAC state.
- If several profiles share the same EQ, the header reports multiple matches. If you change settings outside the app, open the DX5 II menu and choose **Refresh**.

### Move your library between Windows and Linux

1. Choose **+ Add → Export entire library…** to save one `.dx5lib` file. It includes device order, assigned pictures, all named tunings, selections, saved response data and the auto-preview setting.
2. Copy the file to the other computer. Use v1.0.4 or later on both computers.
3. Choose **Import library…** on the welcome screen or **+ Add → Import library…**. Review the counts before confirming.

Import replaces the destination library. If it contains devices, the app saves a recovery copy under `library-backups` first. Keep exports private because they are unencrypted. Import leaves DAC slots and hardware backups alone.

### Windows 11 x64

[Download the installer](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.1.1/DX5-Studio-v1.1.1-Windows-x64-Setup.exe) · [SHA-256](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.1.1/DX5-Studio-v1.1.1-Windows-x64-Setup.exe.sha256)

Close DX5 Studio and run Setup. Python, Qt, USB HID support and the EQ fitter are included. The installer is unsigned, so Windows may show an unknown publisher warning.

### Linux x86-64

[Download the AppImage](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.1.1/DX5-Studio-v1.1.1-x86_64.AppImage) · [SHA-256](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.1.1/DX5-Studio-v1.1.1-x86_64.AppImage.sha256)

Close the older app, allow the AppImage to run as a program and double-click it. The launcher automatically extracts if FUSE is unavailable. To verify and launch from a terminal, download both files into the same folder and run

```bash
sha256sum -c DX5-Studio-v1.1.1-x86_64.AppImage.sha256
chmod +x DX5-Studio-v1.1.1-x86_64.AppImage
./DX5-Studio-v1.1.1-x86_64.AppImage
```

Close other DAC controllers and lower the volume before previewing. If auto-preview is enabled, selecting a tuning can change playback.

Independent project, unaffiliated with Topping.
