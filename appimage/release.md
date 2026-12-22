### New 3D filter response graph

The illuminated front edge shows the modeled EQ gain before preamp. A color gradient connects the frequency ranges to the curve and live readout. The mesh behind the curve adds depth to the same response.

- Select **3D** to switch between the new depth view and a flat graph. Both use the same frequency and dB scales.
- Hover for a reading or click to pin a frequency while switching tunings. Click again or press Esc to release it.
- Use **Bands** to see individual filters, or expand the graph for a closer look.

Display changes leave playback and saved filters untouched. Existing v1.0.4 libraries and exports work without conversion.

### Move your library between Windows and Linux

1. Choose **Library → Export entire library…** to save one `.dx5lib` file. It includes device order, assigned pictures, all named tunings, selections, saved response data and the auto-preview setting.
2. Copy the file to the other computer. Use v1.0.4 or later on both computers.
3. Choose **Import library…** on the welcome screen or **Library → Import library…**. Review the counts before confirming.

Import replaces the destination library. If it contains devices, the app saves a recovery copy under `library-backups` first. Keep exports private because they are unencrypted. Import leaves DAC slots and hardware backups alone.

### Windows 11 x64

[Download the installer](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.0.5/DX5-Studio-v1.0.5-Windows-x64-Setup.exe) · [SHA-256](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.0.5/DX5-Studio-v1.0.5-Windows-x64-Setup.exe.sha256)

Close DX5 Studio and run Setup. Python, Qt, USB HID support and the EQ fitter are included. The installer is unsigned, so Windows may show an unknown publisher warning.

### Linux x86-64

[Download the AppImage](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.0.5/DX5-Studio-v1.0.5-x86_64.AppImage) · [SHA-256](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.0.5/DX5-Studio-v1.0.5-x86_64.AppImage.sha256)

Close the older app, allow the AppImage to run as a program and double-click it. The launcher automatically extracts if FUSE is unavailable. To verify and launch from a terminal, download both files into the same folder and run

```bash
sha256sum -c DX5-Studio-v1.0.5-x86_64.AppImage.sha256
chmod +x DX5-Studio-v1.0.5-x86_64.AppImage
./DX5-Studio-v1.0.5-x86_64.AppImage
```

Close other DAC controllers and lower the volume before previewing. If auto-preview is enabled, selecting a tuning can change playback.

Independent project, unaffiliated with Topping.
