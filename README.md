# GTA VI Early Cheats

Unlock all **61 built-in controller cheats** on a GTA VI story save for PS5. Choose the PS5 profile and the save slot by mission name and timestamp. The app backs up the original slot, applies the unlock and reads the edited slot back from the console to verify it.

**Tested game** · PPSA38500 · 01.002.001 · PS5 firmware 13.60

## Download v1.0.1

| Edition | Download |
| --- | --- |
| Windows x64 | [Desktop app for Windows](https://github.com/Eizovoid/GTA-VI-Early-Cheats/releases/download/v1.0.1/GTA-VI-Early-Cheats-1.0.1-Windows-x64.zip) |
| Apple silicon Mac | [Desktop app for macOS](https://github.com/Eizovoid/GTA-VI-Early-Cheats/releases/download/v1.0.1/GTA-VI-Early-Cheats-1.0.1-Mac-Apple-Silicon.zip) |
| Python 3.9+ on Windows, macOS, Linux or Android (Termux) | [Single Python file](https://github.com/Eizovoid/GTA-VI-Early-Cheats/releases/download/v1.0.1/GTA_VI_Early_Cheats.py) |

Extract the entire desktop ZIP so the **PS5 Helper** folder stays beside the app. Both ZIPs contain `PS5 Helper/GTA-VI-Early-Cheats-Session-Helper-12.6.31.elf`, identical to the [standalone helper](https://github.com/Eizovoid/GTA-VI-Early-Cheats/releases/download/v1.0.1/GTA-VI-Early-Cheats-Session-Helper-12.6.31.elf). Use **Send session helper** for the app’s first-time no-tile setup. The interface opens in a browser on the same device. [Release notes](https://github.com/Eizovoid/GTA-VI-Early-Cheats/releases/tag/v1.0.1) · [SHA-256 checksums](https://github.com/Eizovoid/GTA-VI-Early-Cheats/releases/download/v1.0.1/SHA256SUMS.txt)

### Run the Python edition

From the folder containing the download, run `python3 GTA_VI_Early_Cheats.py` on macOS or Linux, or `py GTA_VI_Early_Cheats.py` on Windows. On a 64-bit Android phone, put the file in **Downloads** and run these commands in Termux.

```sh
pkg install python
termux-setup-storage
python ~/storage/downloads/GTA_VI_Early_Cheats.py
```

Allow storage access so Termux can read the download. The script offers one-time setup of the Termux libraries for live console access. Follow the local link it prints if the browser does not open automatically. The phone connects directly to the PS5 and can complete the edit on its own.

The Python edition downloads the verified connection engine when needed and caches it on your device. Live mode supports 64-bit x64 and ARM64 Windows, macOS and compatible glibc Linux environments, including 64-bit Termux with its glibc libraries. To edit a separately exported inner story save, use `--file /path/to/SARC0003`. That mode writes a separate copy and does not require the connection engine.

## Connect your console

Use a homebrew PS5 and a device on the same local network. The PS5 can stay offline. On the first ASAV edit the device downloads the save-format reader and verifies its SHA-256 fingerprint. Your save stays on your PS5 and your device.

- **PS5Upload already running.** Enter the PS5’s IP and choose **Connect**. **Send session helper** will also reuse a running helper and open the profile picker.
- **After reboot.** Start elfldr and FTP on the PS5. Enter its IP and choose **Send session helper**. The app checks the console over FTP on port 2121 and sends the matching, verified ELF through elfldr on port 9021. The profile picker opens when the save service is ready.
- **Existing installations.** The app checks the stored helper fingerprint, the most recent recorded startup when available, and the Minion launcher files and preferences. The supported stock releases are **12.6.31** and **13.0.3**. If the installed release is newer, customized or ambiguous, start that helper yourself and choose **Connect**. The app never replaces the stored helper ELF.
- **Fresh installations.** The app verifies a no-tile preference before sending. A full reboot ends the helper session. The sender creates no Payload Manager entry or autoload entry. Settings and helper logs may persist.

## Unlock a save

1. In GTA VI, make a spare manual save and close the game.
2. In the app, choose the **PS5 profile**, then the **story slot**. If two slots have the same mission name, check the slot ID and timestamp.
3. Review **Selected save** and click **Back up and unlock this slot**. Wait for the verification result. The app displays the original backup’s location on your device.
4. Launch GTA and load that slot. Open **Progress → Cheats** to see the combinations. During gameplay, open the in-game phone, hold **L1 + R1**, then enter the displayed D-pad sequence.

The edit marks the 61 cheats and their challenges as unlocked and sets the story unlock flag needed to use them early. Your mission progress stays intact. The shared flag can also expose post-story menus. The game’s usual restrictions during a cheat session still apply.

## Backups and compatibility

Each run creates a backup for the selected profile and slot. It includes the original save image, the inner `SARC` file and a record identifying the slot. To undo an edit, open the same slot in a compatible save manager and restore its original inner file.

- **Windows** · `%LOCALAPPDATA%\GTA VI Early Cheats\Backups`
- **macOS** · `~/Library/Application Support/GTA VI Early Cheats/Backups`
- **Linux and Termux** · `$XDG_DATA_HOME/GTA VI Early Cheats/Backups` (by default `~/.local/share/GTA VI Early Cheats/Backups`)

The reboot fix was tested against a PS5 on firmware 13.60 using an ARM64 Termux test environment. Send started the stopped helper and returned to the profile picker. A second Send reused it. The checked launcher files, preferences, registration records and story saves matched their pre-test values. Windows x64 testing used Wine. Other title IDs, game updates and firmware versions are unverified.

## Credits

- **EizoVoid** · Cheat mapping, early-unlock testing and the desktop and Python editions. [GitHub profile](https://github.com/Eizovoid)
- **phantomptr and the PS5Upload contributors** · Console save access, desktop transfer engine and bundled session helper, version 12.6.31. [Upstream release](https://github.com/phantomptr/ps5upload/releases/tag/v12.6.31) · [Matching 13.0.3 release](https://github.com/phantomptr/ps5upload/releases/tag/v13.0.3) · [12.6.31 source and build instructions](https://github.com/phantomptr/ps5upload/tree/v12.6.31) · [Upstream license](PS5Upload-LICENSE.txt)
- **alfizari** · The ASAV reader and writer used to open and rebuild GTA VI story files. [Pinned source revision](https://github.com/alfizari/GTA-6-Save-decrypt/tree/ea3b8f4b83cd50c49c253016258994c5e912d7a9)
