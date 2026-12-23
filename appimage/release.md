### Fill missing tunings for an existing IEM

Select an IEM and click **Fill missing** beside its name. The app checks Squiglink and AutoEQ, then shows what it added.

- Missing V, U and W tunings use the saved measurement or Original PEQ. A blank profile needs a matching measurement or AutoEQ correction to create Original.
- Setup checks headroom and adds distinct AutoEQ alternatives up to three total. Use **More** to select them or **Compare** to toggle the curves.
- Existing profiles, custom names, pictures and the selected tuning stay in place. Rerunning the check with the same sources skips duplicates. No filters are sent to the DAC.
- Use **IEM updates** to review alternate fits or revised measurements separately. For a new IEM, choose **+ Device → Set up IEM**.

### Move your library between Windows and Linux

1. Choose **Library → Export entire library…** to save one `.dx5lib` file. It includes device order, assigned pictures, all named tunings, selections, saved response data and the auto-preview setting.
2. Copy the file to the other computer. Use v1.0.4 or later on both computers.
3. Choose **Import library…** on the welcome screen or **Library → Import library…**. Review the counts before confirming.

Import replaces the destination library. If it contains devices, the app saves a recovery copy under `library-backups` first. Keep exports private because they are unencrypted. Import leaves DAC slots and hardware backups alone.

### Windows 11 x64

[Download the installer](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.0.11/DX5-Studio-v1.0.11-Windows-x64-Setup.exe) · [SHA-256](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.0.11/DX5-Studio-v1.0.11-Windows-x64-Setup.exe.sha256)

Close DX5 Studio and run Setup. Python, Qt, USB HID support and the EQ fitter are included. The installer is unsigned, so Windows may show an unknown publisher warning.

### Linux x86-64

[Download the AppImage](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.0.11/DX5-Studio-v1.0.11-x86_64.AppImage) · [SHA-256](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.0.11/DX5-Studio-v1.0.11-x86_64.AppImage.sha256)

Close the older app, allow the AppImage to run as a program and double-click it. The launcher automatically extracts if FUSE is unavailable. To verify and launch from a terminal, download both files into the same folder and run

```bash
sha256sum -c DX5-Studio-v1.0.11-x86_64.AppImage.sha256
chmod +x DX5-Studio-v1.0.11-x86_64.AppImage
./DX5-Studio-v1.0.11-x86_64.AppImage
```

Close other DAC controllers and lower the volume before previewing. If auto-preview is enabled, selecting a tuning can change playback.

Independent project, unaffiliated with Topping.
