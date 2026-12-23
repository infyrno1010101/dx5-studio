# DX5 Studio

**A Windows and Linux desktop app for managing parametric EQ on the Topping DX5 II.** Keep a local library of IEMs and headphones, compare tunings while music plays, and choose which profiles occupy the DAC’s ten slots.

New installations start with an empty library. No personal device list, EQ settings, photos, DAC snapshots or reviewer measurements are distributed.

## What's active on the DX5 II

The header shows the last EQ state read from the DAC while you browse. **Slot** identifies a saved preset. **Temporary EQ** identifies a preview. When exactly one library tuning matches, the header shows its device and tuning name. These names identify the EQ profile, not the headphones physically plugged into the DAC.

- Green checks mark the matching tuning. Orange highlights a different selection you're viewing. Choose **Apply to DX5 II** to use it.
- **PEQ OFF** means correction is bypassed. **Offline** means the app can't confirm the DAC state.
- If several profiles share the same EQ, the header reports multiple matches. If you change settings outside the app, open the DX5 II menu and choose **Refresh**.

## Workspace

- Search by name or device type. Clear search to drag devices or reorder with **Alt + Up / Down**. Use **+ Add** for new devices, AutoEQ, text files and library transfers.
- **Filter table** folds away beneath the graph. Expand the graph to hide the sidebar and header. **Compare** includes custom tunings as well as Original, V, U, W, AutoEQ and Squiglink.
- Open **DX5 II** to apply the selected profile, switch slots, manage backups or refresh the connection. **Temporary EQ** means the DAC is playing an audition rather than a saved slot. **PEQ** toggles bypass.
- The firmware number beside **DX5 II** opens [TOPPING downloads](https://www.toppingaudio.com/downloads). The app checks that public page on connection and daily while connected. It sends no library data or firmware number. A newer DX5 II listing turns the text amber and adds **Update**. Hover for details or choose **Check for firmware updates** in the DAC menu. If the check fails, the installed version stays visible without an update claim. Firmware installation is manual.

## Download for Windows 11 x64

[Download the v1.1.1 Windows installer](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.1.1/DX5-Studio-v1.1.1-Windows-x64-Setup.exe) · [SHA-256 checksum](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.1.1/DX5-Studio-v1.1.1-Windows-x64-Setup.exe.sha256)

Close DX5 Studio and run the installer. It includes Python, Qt, USB HID support and the EQ fitter. Setup works offline, installs for your account and creates desktop and Start menu shortcuts. The installer is unsigned and Windows may show an unknown publisher warning.

See the [Windows guide](windows/README.md) for storage, removal and build instructions.

## Download for Linux

[Download the v1.1.1 AppImage](https://github.com/infyrno1010101/dx5-studio/releases/download/v1.1.1/DX5-Studio-v1.1.1-x86_64.AppImage) for x86-64 Linux. It includes Python, Qt and the EQ fitter. In your file manager, allow the file to run as a program and double-click it. Or run the following in the download directory for v1.1.1.

```bash
chmod +x DX5-Studio-v1.1.1-x86_64.AppImage
./DX5-Studio-v1.1.1-x86_64.AppImage
```

Check the lower-right corner of the main window to confirm which version is running.

On desktops without usable FUSE, the launcher automatically extracts to a temporary directory and starts the app. A terminal may report the fallback. The package uses the desktop’s Fontconfig library. To skip the mount attempt entirely, run `./DX5-Studio-v1.1.1-x86_64.AppImage --appimage-extract-and-run`. Both installation methods share your local library. Close the first instance before switching. The AppImage needs normal USB HID permissions for hardware control.

## Install from source on Linux

Use Linux with Python 3.11 or newer, pip, venv and a Qt-compatible desktop. Clone or extract this repository into a permanent directory. From that directory run the following as your normal user.

```bash
./install.sh
./run.sh
```

The installer downloads dependencies from PyPI into `.venv` and adds a per-user applications menu entry. It uses this checkout directly. To update a clone, close the app, run `git pull --ff-only` and rerun `./install.sh`. To uninstall, remove the `dx5-studio.desktop` launcher from `$XDG_DATA_HOME/applications` (normally `~/.local/share/applications`). Keep a copy of your library and any backups before removing the checkout.

The library works offline without a DAC. For playback, connect the DX5 II by USB and close other controllers. If it stays offline, check your distribution’s USB HID permissions for your desktop user, reconnect and click **Refresh**. Avoid running the GUI as root.

## Move a library between computers

Use a build with the library transfer feature on both computers (v1.0.4 or later). The v1.0.3 packages do not read these files.

1. On the first computer, choose **+ Add → Export entire library…**. Save the single `.dx5lib` file and copy it to the new computer without unpacking it.
2. On the new computer, choose **Import library…** on the welcome screen or **+ Add → Import library…**. Check the device, tuning and picture counts and the auto-preview setting.
3. Confirm to replace the local library. The app saves the previous nonempty library in the data folder’s `library-backups` directory first. Import that backup to undo the replacement.

This private, unencrypted file includes device order, selected device, named tunings and selections, filter text, saved response data, assigned pictures and auto-preview. Keep it private. Hardware slots, DAC backups, unused pictures and downloaded search caches stay on the original computer. Import does not send audio commands. If auto-preview is enabled, selecting a tuning afterward can change playback.

## Inspect the filter response

Use **••• → Add AutoEQ tuning…** to save a separate correction for the current device. Confirm the model and measurement source. The app preserves the downloaded filters, lowers the preamp if needed for 1 dB of modeled headroom, and records the source and original preamp in the tuning text. Enable **Compare** to see all saved AutoEQ curves for this device alongside Original, V, U and W. The AutoEQ row uses each source or saved name. Click a name to hide or restore that curve. To select an AutoEQ tuning for playback, use **More**.

The profile details flag preamps outside the preferred −8 to −1 dB range or below 1 dB of modeled headroom. Headroom uses the combined enabled filters from 10 Hz to 20 kHz at six sample rates. Some boosts need more attenuation than −8 dB. Existing tunings stay unchanged.

The graph shows the combined EQ gain from 20 Hz to 20 kHz, modeled at 48 kHz before preamp. Hover to read the gain at a frequency. Click to pin that frequency while switching tunings, then click again or press Esc to release it.

Select **Compare** to overlay saved quick tunings on one scale. Original is cyan, V is orange, U is mint and W is violet. The selected curve has a brighter edge and a mesh in 3D. Hover or pin a frequency to read every gain before preamp. Click a name or reading inside the graph to hide that curve. Click its dimmed label to restore it. At least one curve stays visible. If you hide the selected tuning, the first visible curve takes over the mesh and peak reading. This leaves playback and any pinned frequency unchanged. Saved Squiglink variants appear on their own reviewer row alongside AutoEQ. Compare appears when at least two quick, AutoEQ or Squiglink tunings are available and one is selected. The graph shows the filter correction before preamp, not the measured IEM response. Switching between **Compare** and **Bands** only changes the display.

The bright front edge gives the gain at each frequency. The mesh behind it adds depth to that same curve. Select **3D** to toggle the mesh without changing the filters or the pinned reading.

Use **Bands** to see how each active filter contributes to the curve. The expand button hides the table for a larger view. Both controls leave playback unchanged.

## Set up an IEM in one click

Choose **+ Add → New device**, enter the brand, model and edition, then click **Set up IEM**. Setup searches both catalogs, refreshing missing or day-old indexes. Check the suggested model or tips if a choice appears. Cancel before saving to leave the library unchanged.

Original uses the first usable standard Squiglink stereo pair with the Balanced target and +8 dB bass shelf. If only AutoEQ works, Original uses the first compatible correction with headroom checked. The app generates V, U and W at zero additional bass trim and saves up to three distinct AutoEQ alternatives under **More**. Setup saves locally without applying filters to the DAC.

Photo lookup runs in the background after saving. Use **••• → Choose picture online…** to replace a missing or incorrect photo. If no usable profile is available, select **Manual entry…** to add an unconfigured device. For an existing IEM, select it and click **Fill missing** beside the tuning controls. This checks both catalogs, verifies a linked or standard Squiglink pair when available and fills missing V, U and W profiles from the saved measurement or Original PEQ. Renamed variations keep their place. An empty device needs a matching measurement or AutoEQ profile to create Original. Setup adds distinct AutoEQ alternatives up to three total and leaves existing tunings, selection, picture and DAC slots alone. Use **IEM updates** to inspect revisions or alternate fits separately.

## Compare tunings

1. Choose **+ Add → New device → Manual entry…** for a manual entry or import a profile from **AutoEq**, **Squiglink** or **Import TXT**. For either online catalog, click its refresh button on first use.
2. Use **+** to generate and save each desired variation. Keep the default names V-shaped, U-shaped and W-shaped for the quick buttons.
3. Lower the volume. With **Auto-preview** checked, click a tuning or press its key while the main window has focus. Only saved variations have shortcuts.

| Key | Tuning | Expected emphasis |
| --- | --- | --- |
| **1** | Original | The device’s base PEQ |
| **2** | V | Bass and treble with recessed vocals |
| **3** | U | Gentler bass and treble lift |
| **4** | W | Bass, vocal presence and highs |

**Original** is the base correction. Use the **PEQ** toggle to hear bypassed playback. Preview enables PEQ and leaves the stored presets intact. Switch to a saved slot to exit preview.

> [!WARNING]
> This is an independent, unofficial application. Export your slots before the first write. Pause playback and lower volume before replacing a preset. Avoid disconnecting the DAC during transfers. A failed preview may leave some filters applied. See [slot management and recovery](#manage-slots).

## Playback and local storage

- Lower your volume first. Select a photo to inspect the filters. **Switch to profile** selects a saved preset with matching filters and preamps and enables PEQ. **Switch slot** also works with the factory presets.
- **Preview on DX5 II** uses the device’s temporary audition mode for unmatched profiles. Close other DAC controllers first. Avoid changing DAC settings during a transfer. The app checks preview mode before sending filters and checks its identifier afterward. The protocol does not verify individual preview bands. A failed write may leave a partial preview. Select a saved slot to exit preview, including before quitting if desired. Closing the app leaves playback alone.
- **PEQ** toggles correction. **Refresh** rereads the device after external changes or reconnection. **Manage slots → Export all slots** saves the last device read as JSON. Refresh first if settings changed elsewhere.
- **•••** lets you edit, duplicate, remove, export, or change pictures locally. **Import TXT** accepts stereo APO with a preamp from −12 to 0 dB and up to ten PK, LS/LSC or HS/HSC filters. Saved changes go into `%LOCALAPPDATA%\DX5 Studio` on Windows and the XDG data directory (normally `~/.local/share/dx5-studio`) on Linux. The original files stay intact. The curve uses a 48 kHz biquad model before preamp.

USB backend [dx5ii-cli 0.1.1](https://pypi.org/project/dx5ii-cli/0.1.1/) is an unofficial implementation targeting firmware 2.58. Slot replacement and readback were verified here on 2.63. This project uses private preview helpers pinned to that version. Product photos are downloaded locally. A fresh checkout displays the app icon until you choose a picture.

## Devices and community profiles

Drag a device to a new position in the library, or select it and use Alt + Up or Down. Order is saved locally and leaves DAC slot numbers unchanged. Use **+ Add → New device** to enter an IEM or headphones. You can leave the filters blank, then use **••• → Choose local picture…** and attach filters later. Selecting a device never changes playback. For an unconfigured model, click **Turn PEQ off** for bypass. This changes the global DAC PEQ switch.

**AutoEq** downloads the [results index](https://github.com/jaakkopasanen/AutoEq/blob/master/results/INDEX.md) when you click **Refresh catalog from GitHub**. Search the local index by model and source, check variants and select **Load selected PEQ for review**. Profiles outside supported ranges are rejected. Downloading never applies PEQ.

## Multiple tunings per device

1. Select a configured IEM or headphone and click **+**. This works offline, including for devices imported from AutoEq or Squiglink.
2. Choose a **Signature**. V-shaped emphasizes bass and highs and pushes voices back. U-shaped gives a gentler lift at both ends. W-shaped also brings voices forward. You can also choose Balanced, Warm, Vocal, Bright or Relaxed.
3. Adjust bass by up to ±6 dB and click **Generate PEQ**. Review the graph, give the tuning a name and click **Save tuning**. The original stays available.
4. Lower the volume and close other DAC controllers. With **Auto-preview** enabled (the default), clicking **Original**, **V**, **U** or **W** enables PEQ and plays that tuning temporarily. With the main window focused, press **1** for Original, **2** for V, **3** for U or **4** for W. The highlighted button shows your selection. Find additional named tunings under **More**. If you switch quickly, the current transfer finishes and only the latest choice follows. Selecting a device alone leaves playback unchanged.
5. Uncheck **Auto-preview** to browse tunings silently. This preference persists across launches. Use **Preview on DX5 II** or **Switch to profile** for manual playback. To leave preview, choose a saved slot and click **Switch slot**.

**Save and choose slot…** opens **Manage slots** after saving locally. Each tuning stored on the DAC uses one of ten slots. Local alternatives use no slots. Use **Manage** to rename a tuning or remove an extra tuning. Removing the device removes all its local tunings.

The signatures are custom targets. The app fits ten filters using the device’s relative response when available. Without measurements it applies the requested change to the original PEQ. In that case the graph estimates the filter effect only. Each new tuning starts from the same baseline, so adjustments do not accumulate.

## Manage slots

Select **Manage slots**, choose the destination on the left and the source on the right. Local library includes configured devices only. Names must be unique and fit in 14 UTF-8 bytes. To restore an individual slot, choose **Open JSON backup…** and select your exported backup or a snapshot from the local backups directory. The optional **Original backup** entry is available only on installations with a user-provided snapshot named `original.json` in the backups directory. Restore uses decoded settings, not raw firmware data. Replacing an entry in the local library alone does not write to the DAC.

Before writing, exit preview, pause playback, lower volume and close other controllers. The app rereads the device, checks the destination, saves a timestamped snapshot in the data folder’s `backups` directory, temporarily mutes the DAC and selects the destination. It verifies the saved filters and name, then returns to the prior slot and mute state. Editing the active slot changes its sound. Avoid unplugging or using the remote during this process. If verification fails during programming, the app attempts rollback. After an interrupted write, check mute, refresh and restore the affected slot from the last good backup as needed.

## Squiglink measurements

1. Open **Measurements → Browse Squiglink** and click **Refresh catalogs** on first use. This downloads the [public Squiglink directory](https://squig.link/squigsites.json) and IEM catalogs for offline searches. Search by brand, model, variant or reviewer. Narrow broad searches to see results beyond the first 300 matches.
2. Select the correct tips, tuning switches and source version where listed. Choose a **Signature**, set the target bass shelf (0–12 dB, default +8 dB) and click **Generate PEQ**. The app fetches the two measurement files directly from the selected source and computes a shared stereo correction locally. Review the model, graph and preamp, then adjust the library name if needed.
3. **Add to library** saves the profile for offline use. **Add and choose slot…** saves it locally and opens the slot manager. Click a destination, check the short device name and confirm the replacement. Canceling the slot dialog keeps the local profile. **••• → Choose local picture…** assigns a photo. For a device without PEQ, use Squiglink inside its empty profile to keep its existing picture.
4. To try a profile before writing, add it to the library and use **Preview on DX5 II**. Return to a stored slot before writing.

Search and saved PEQs work offline. Generating a new fit requires network access. The app reads standard IEM catalogs and L/R files (or the first L1/R1 pair). It excludes separate 5128, earbud and headphone catalogs. Some sites have missing channels, custom file layouts or site-specific calibrations. The generator uses the raw source files without site-specific display compensation, so graphs may differ. If measurements cannot be loaded or validated, try another reviewer. No alternate model is substituted.

**Measurements → IEM updates** checks the IEMs in your library for new or revised stereo measurements. Use **Check now** or enable **Check daily while DX5 Studio is open**. The first successful check records a baseline. When due, the app checks at startup or within 15 minutes while open. It does not run while closed.

The checker refreshes the public catalogs and fetches matching measurement files from reviewer sites. It uses saved Squiglink links, normalized model names and known aliases. Review the edition, tips and reviewer before using a match. Expand a device, select a result and choose **Review in Squiglink**. Select **Generate PEQ** and **Save tuning** to add a separate correction to that IEM. Use **Compare** to toggle its curve or **More** to select it for playback. Unavailable pairs are retried on the next check. Checks leave your tunings, playback and DAC slots alone. The schedule and measurement history stay on this computer.

The local fitter uses the [AutoEq in-ear target](https://github.com/jaakkopasanen/AutoEq/blob/master/targets/AutoEq%20in-ear.csv), normalizes the mean of the left and right SPL traces at 1 kHz, and fits eight peaks and two shelves. It smooths the upper frequencies, checks the rounded filters at six sample rates, and reserves at least 1 dB of modeled headroom. The chart shows the prediction before preamp. It cannot account for your ear shape, seal or individual unit variation. The AutoEq target uses the [MIT license](assets/AutoEq-LICENSE.txt).

## Automatic pictures

Adding a profile from Squiglink or AutoEq looks up a picture in the background. The app uses the original catalog model even if you change the library name. It keeps pictures already assigned to devices and first checks cached pictures. Hover over the picture for source information.

When a lookup is needed, the app sends the model query to public audio storefronts using [Shopify predictive search](https://shopify.dev/docs/api/ajax/reference/predictive-search). It tries Headphone Zone, Headphones.com, HiFiGo, ShenzhenAudio and Linsoul, with Sony World first for Sony models. It downloads matching images from Shopify's CDN and stores PNG files in the data folder’s `pictures` directory. No PEQ values, device settings or library files are uploaded.

The product matcher skips accessories and uncertain model names. A match can still have a different color or revision. Use **••• → Choose picture online…** to retry with a more precise model name, or **••• → Choose local picture…** to choose a local image. A failed lookup leaves the profile usable and never changes the DAC. Manual devices and TXT imports can use the same menu.

## Choosing a different photo

Open **••• → Choose picture online…**. Click a thumbnail to inspect it at a larger size. Adjust the search text if needed. Choose **Use picture** to save that photo to this profile or **Cancel** to leave it unchanged. The chooser keeps your current picture available for comparison. **Load more** appears for longer galleries.

New models use store search and [public product galleries](https://shopify.dev/docs/api/ajax/reference/product). Previews are cached temporarily in memory. Only the selected replacement is saved.

## Sound signatures

The library shows stock tuning when measurements are available. Hover over a row or select it for the predicted change with PEQ. **Guide** explains the shapes. These are estimates relative to a target, not listening tests. An EQ-only label describes filter balance when no matching measurements are available.

Each measured profile uses six averages on a logarithmic frequency grid (35–80, 80–180, 220–650, 800–1700, 2000–3800 and 4500–8500 Hz). The app compares bass and treble to the three middle bands after subtracting the reference response. Its descriptive rules use at least 3 dB of emphasis at both ends for V and 1.25 dB for U. W requires bass, central mids and treble to stand out at least 2 dB above their neighboring dips. Other patterns receive labels such as Warm or Relaxed. These thresholds are app heuristics. Preamp changes affect level and do not change the label.

AutoEq imports fetch the measurement CSV alongside the filters and use the catalog's error relative to its own target. If that file is unavailable the PEQ still loads. Squiglink uses a fixed AutoEq in-ear reference with 8 dB bass shelf, so custom bass settings change the predicted sound but leave the stock estimate alone. The orange filter graph shows the EQ adjustment, not the headphone's acoustic response.

## Development and licensing

See [Contributing](CONTRIBUTING.md) for the project layout and hardware-free tests. Follow the [security reporting guide](SECURITY.md) for sensitive issues.

Original DX5 Studio code and documentation are licensed under [GPL-3.0-only](LICENSE). Third-party material retains its own terms. See [third-party notices](NOTICE.md) for data sources and dependencies.
