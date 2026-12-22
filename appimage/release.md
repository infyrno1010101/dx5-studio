### Compare Original, V, U and W

Select **Compare** to see your saved quick tunings on one frequency and gain scale. Original is cyan, V is orange, U is mint and W is violet. The selected curve has a brighter edge and a depth mesh in 3D.

- Hover or click to pin a frequency and read each curve’s gain before preamp. Press Esc to release the pin.
- Switch between 3D and flat views, or expand the graph. Select **Bands** to inspect individual filters instead.
- Compare appears when you have at least two saved quick tunings and one is selected. It uses your existing filters and leaves playback unchanged.

With auto-preview on, selecting a tuning with the buttons or keys **1–4** changes playback. Existing libraries and exports need no conversion.

### Move your library between Windows and Linux

1. Choose **Library → Export entire library…** to save one `.dx5lib` file. It includes device order, assigned pictures, all named tunings, selections, saved response data and the auto-preview setting.
2. Copy the file to the other computer. Use v1.0.4 or later on both computers.
3. Choose **Import library…** on the welcome screen or **Library → Import library…**. Review the counts before confirming.

Import replaces the destination library. If it contains devices, the app saves a recovery copy under `library-backups` first. Keep exports private because they are unencrypted. Import leaves DAC slots and hardware backups alone.

### Windows 11 x64

[Download the installer](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.0.6/DX5-Studio-v1.0.6-Windows-x64-Setup.exe) · [SHA-256](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.0.6/DX5-Studio-v1.0.6-Windows-x64-Setup.exe.sha256)

Close DX5 Studio and run Setup. Python, Qt, USB HID support and the EQ fitter are included. The installer is unsigned, so Windows may show an unknown publisher warning.

### Linux x86-64

[Download the AppImage](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.0.6/DX5-Studio-v1.0.6-x86_64.AppImage) · [SHA-256](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.0.6/DX5-Studio-v1.0.6-x86_64.AppImage.sha256)

Close the older app, allow the AppImage to run as a program and double-click it. The launcher automatically extracts if FUSE is unavailable. To verify and launch from a terminal, download both files into the same folder and run

```bash
sha256sum -c DX5-Studio-v1.0.6-x86_64.AppImage.sha256
chmod +x DX5-Studio-v1.0.6-x86_64.AppImage
./DX5-Studio-v1.0.6-x86_64.AppImage
```

Close other DAC controllers and lower the volume before previewing. If auto-preview is enabled, selecting a tuning can change playback.

Independent project, unaffiliated with Topping.
