## The v1.1.0 workspace

- Search by name or device type. Clear search to drag devices or reorder with **Alt + Up / Down**. Use **+ Add** for new devices, AutoEQ, text files and library transfers.
- **Filter table** folds away beneath the graph. Expand the graph to hide the sidebar and header. **Compare** includes custom tunings as well as Original, V, U, W, AutoEQ and Squiglink.
- Open **DX5 II** to apply the selected profile, switch slots, manage backups or refresh the connection. **Temporary EQ** means the DAC is playing an audition rather than a saved slot. **PEQ** toggles bypass.
- The firmware number beside **DX5 II** opens [TOPPING downloads](https://www.toppingaudio.com/downloads). The app checks that public page on connection and daily while connected. It sends no library data or firmware number. A newer DX5 II listing turns the text amber and adds **Update**. Hover for details or choose **Check for firmware updates** in the DAC menu. If the check fails, the installed version stays visible without an update claim. Firmware installation is manual.

### Move your library between Windows and Linux

1. Choose **+ Add → Export entire library…** to save one `.dx5lib` file. It includes device order, assigned pictures, all named tunings, selections, saved response data and the auto-preview setting.
2. Copy the file to the other computer. Use v1.0.4 or later on both computers.
3. Choose **Import library…** on the welcome screen or **+ Add → Import library…**. Review the counts before confirming.

Import replaces the destination library. If it contains devices, the app saves a recovery copy under `library-backups` first. Keep exports private because they are unencrypted. Import leaves DAC slots and hardware backups alone.

### Windows 11 x64

[Download the installer](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.1.0/DX5-Studio-v1.1.0-Windows-x64-Setup.exe) · [SHA-256](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.1.0/DX5-Studio-v1.1.0-Windows-x64-Setup.exe.sha256)

Close DX5 Studio and run Setup. Python, Qt, USB HID support and the EQ fitter are included. The installer is unsigned, so Windows may show an unknown publisher warning.

### Linux x86-64

[Download the AppImage](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.1.0/DX5-Studio-v1.1.0-x86_64.AppImage) · [SHA-256](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.1.0/DX5-Studio-v1.1.0-x86_64.AppImage.sha256)

Close the older app, allow the AppImage to run as a program and double-click it. The launcher automatically extracts if FUSE is unavailable. To verify and launch from a terminal, download both files into the same folder and run

```bash
sha256sum -c DX5-Studio-v1.1.0-x86_64.AppImage.sha256
chmod +x DX5-Studio-v1.1.0-x86_64.AppImage
./DX5-Studio-v1.1.0-x86_64.AppImage
```

Close other DAC controllers and lower the volume before previewing. If auto-preview is enabled, selecting a tuning can change playback.

Independent project, unaffiliated with Topping.
