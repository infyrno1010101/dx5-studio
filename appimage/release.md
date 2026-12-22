### Automatic Squiglink checks and 3D comparison

- Open **IEM updates** to check your library now or opt into daily checks while the app is open. The first successful check sets a baseline. Later checks flag new sources and revised stereo measurements.
- Checks contact public Squiglink catalogs and matching reviewer sites. The schedule and history stay on this computer. Checks leave playback, saved filters and DAC slots alone.
- Expand an IEM, check the edition and tips, then choose **Review in Squiglink → Generate PEQ → Save tuning**. The new correction is saved separately from your existing profiles.
- Use **Compare** to see Squiglink and AutoEQ curves on separate rows alongside Original, V, U and W. Click a name to hide or show a curve without changing playback. The graph shows filter gain before preamp.
- Choose a tuning under **More** to listen with auto-preview enabled.

### Move your library between Windows and Linux

1. Choose **Library → Export entire library…** to save one `.dx5lib` file. It includes device order, assigned pictures, all named tunings, selections, saved response data and the auto-preview setting.
2. Copy the file to the other computer. Use v1.0.4 or later on both computers.
3. Choose **Import library…** on the welcome screen or **Library → Import library…**. Review the counts before confirming.

Import replaces the destination library. If it contains devices, the app saves a recovery copy under `library-backups` first. Keep exports private because they are unencrypted. Import leaves DAC slots and hardware backups alone.

### Windows 11 x64

[Download the installer](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.0.9/DX5-Studio-v1.0.9-Windows-x64-Setup.exe) · [SHA-256](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.0.9/DX5-Studio-v1.0.9-Windows-x64-Setup.exe.sha256)

Close DX5 Studio and run Setup. Python, Qt, USB HID support and the EQ fitter are included. The installer is unsigned, so Windows may show an unknown publisher warning.

### Linux x86-64

[Download the AppImage](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.0.9/DX5-Studio-v1.0.9-x86_64.AppImage) · [SHA-256](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.0.9/DX5-Studio-v1.0.9-x86_64.AppImage.sha256)

Close the older app, allow the AppImage to run as a program and double-click it. The launcher automatically extracts if FUSE is unavailable. To verify and launch from a terminal, download both files into the same folder and run

```bash
sha256sum -c DX5-Studio-v1.0.9-x86_64.AppImage.sha256
chmod +x DX5-Studio-v1.0.9-x86_64.AppImage
./DX5-Studio-v1.0.9-x86_64.AppImage
```

Close other DAC controllers and lower the volume before previewing. If auto-preview is enabled, selecting a tuning can change playback.

Independent project, unaffiliated with Topping.
