### Clickable comparison curves

Select **Compare**, then click a tuning name or reading inside the graph to hide or restore its curve. At least one curve stays visible. Hiding a curve keeps the frequency pin, scale and playback unchanged. The first visible curve takes over the 3D mesh if you hide the selected tuning.

### Preamp and AutoEQ improvements

- Profile details flag preamps outside the preferred −8 to −1 dB range and modeled headroom below 1 dB. The check combines enabled filters at six sample rates. Existing profiles stay unchanged.
- Use **Manage → Add AutoEQ tuning…** on a configured device. Check the model, edition and measurement source before saving. Duplicate filters are detected. The new tuning retains the downloaded filters and lowers the preamp if necessary for 1 dB of modeled headroom.
- Choose that tuning under **More** and select **Compare** to see it alongside Original. With auto-preview enabled, selecting a tuning changes playback.

### Move your library between Windows and Linux

1. Choose **Library → Export entire library…** to save one `.dx5lib` file. It includes device order, assigned pictures, all named tunings, selections, saved response data and the auto-preview setting.
2. Copy the file to the other computer. Use v1.0.4 or later on both computers.
3. Choose **Import library…** on the welcome screen or **Library → Import library…**. Review the counts before confirming.

Import replaces the destination library. If it contains devices, the app saves a recovery copy under `library-backups` first. Keep exports private because they are unencrypted. Import leaves DAC slots and hardware backups alone.

### Windows 11 x64

[Download the installer](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.0.7/DX5-Studio-v1.0.7-Windows-x64-Setup.exe) · [SHA-256](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.0.7/DX5-Studio-v1.0.7-Windows-x64-Setup.exe.sha256)

Close DX5 Studio and run Setup. Python, Qt, USB HID support and the EQ fitter are included. The installer is unsigned, so Windows may show an unknown publisher warning.

### Linux x86-64

[Download the AppImage](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.0.7/DX5-Studio-v1.0.7-x86_64.AppImage) · [SHA-256](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.0.7/DX5-Studio-v1.0.7-x86_64.AppImage.sha256)

Close the older app, allow the AppImage to run as a program and double-click it. The launcher automatically extracts if FUSE is unavailable. To verify and launch from a terminal, download both files into the same folder and run

```bash
sha256sum -c DX5-Studio-v1.0.7-x86_64.AppImage.sha256
chmod +x DX5-Studio-v1.0.7-x86_64.AppImage
./DX5-Studio-v1.0.7-x86_64.AppImage
```

Close other DAC controllers and lower the volume before previewing. If auto-preview is enabled, selecting a tuning can change playback.

Independent project, unaffiliated with Topping.
