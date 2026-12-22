### Compare all saved AutoEQ tunings

Select **Compare** to show every saved AutoEQ tuning for the current device alongside Original, V, U and W. Each AutoEQ source has its own color and live gain reading. The labels wrap onto additional rows as needed.

- Click any name or reading inside the graph to hide or restore its curve. At least one curve stays visible. Hide the four quick tunings to compare AutoEQ sources alone.
- Pin a frequency to compare gain before preamp on the same scale. Switching tunings keeps your pin and visible curves. The first visible curve takes over the 3D mesh when you hide the selected tuning.
- Graph controls leave playback unchanged. With auto-preview enabled, selecting a tuning under **More** or using the quick buttons changes playback.
- Use **Manage → Add AutoEQ tuning…** to save another source. Existing libraries and exports work without conversion.

### Move your library between Windows and Linux

1. Choose **Library → Export entire library…** to save one `.dx5lib` file. It includes device order, assigned pictures, all named tunings, selections, saved response data and the auto-preview setting.
2. Copy the file to the other computer. Use v1.0.4 or later on both computers.
3. Choose **Import library…** on the welcome screen or **Library → Import library…**. Review the counts before confirming.

Import replaces the destination library. If it contains devices, the app saves a recovery copy under `library-backups` first. Keep exports private because they are unencrypted. Import leaves DAC slots and hardware backups alone.

### Windows 11 x64

[Download the installer](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.0.8/DX5-Studio-v1.0.8-Windows-x64-Setup.exe) · [SHA-256](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.0.8/DX5-Studio-v1.0.8-Windows-x64-Setup.exe.sha256)

Close DX5 Studio and run Setup. Python, Qt, USB HID support and the EQ fitter are included. The installer is unsigned, so Windows may show an unknown publisher warning.

### Linux x86-64

[Download the AppImage](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.0.8/DX5-Studio-v1.0.8-x86_64.AppImage) · [SHA-256](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.0.8/DX5-Studio-v1.0.8-x86_64.AppImage.sha256)

Close the older app, allow the AppImage to run as a program and double-click it. The launcher automatically extracts if FUSE is unavailable. To verify and launch from a terminal, download both files into the same folder and run

```bash
sha256sum -c DX5-Studio-v1.0.8-x86_64.AppImage.sha256
chmod +x DX5-Studio-v1.0.8-x86_64.AppImage
./DX5-Studio-v1.0.8-x86_64.AppImage
```

Close other DAC controllers and lower the volume before previewing. If auto-preview is enabled, selecting a tuning can change playback.

Independent project, unaffiliated with Topping.
