### One-click IEM setup

Choose **+ Device**, enter the brand and model including the edition, then select **Set up IEM**.

- DX5 Studio searches Squiglink and AutoEQ, checks headroom and saves Original, V, U and W together. A product photo lookup runs in the background.
- Original uses a balanced correction from the first usable standard Squiglink stereo pair. If that fails, the first compatible AutoEQ profile becomes Original.
- Find up to three additional AutoEQ profiles under **More** and toggle their curves in **Compare**.
- Confirm partial matches or tip variants before generating. Use **Manual entry…** for headphones or models without a usable profile.

Setup needs internet access and saves locally. It leaves playback and DAC slots unchanged. Existing libraries work without conversion.

### Move your library between Windows and Linux

1. Choose **Library → Export entire library…** to save one `.dx5lib` file. It includes device order, assigned pictures, all named tunings, selections, saved response data and the auto-preview setting.
2. Copy the file to the other computer. Use v1.0.4 or later on both computers.
3. Choose **Import library…** on the welcome screen or **Library → Import library…**. Review the counts before confirming.

Import replaces the destination library. If it contains devices, the app saves a recovery copy under `library-backups` first. Keep exports private because they are unencrypted. Import leaves DAC slots and hardware backups alone.

### Windows 11 x64

[Download the installer](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.0.10/DX5-Studio-v1.0.10-Windows-x64-Setup.exe) · [SHA-256](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.0.10/DX5-Studio-v1.0.10-Windows-x64-Setup.exe.sha256)

Close DX5 Studio and run Setup. Python, Qt, USB HID support and the EQ fitter are included. The installer is unsigned, so Windows may show an unknown publisher warning.

### Linux x86-64

[Download the AppImage](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.0.10/DX5-Studio-v1.0.10-x86_64.AppImage) · [SHA-256](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.0.10/DX5-Studio-v1.0.10-x86_64.AppImage.sha256)

Close the older app, allow the AppImage to run as a program and double-click it. The launcher automatically extracts if FUSE is unavailable. To verify and launch from a terminal, download both files into the same folder and run

```bash
sha256sum -c DX5-Studio-v1.0.10-x86_64.AppImage.sha256
chmod +x DX5-Studio-v1.0.10-x86_64.AppImage
./DX5-Studio-v1.0.10-x86_64.AppImage
```

Close other DAC controllers and lower the volume before previewing. If auto-preview is enabled, selecting a tuning can change playback.

Independent project, unaffiliated with Topping.
