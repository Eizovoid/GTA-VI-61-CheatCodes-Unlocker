# GTA VI Early Cheats

Unlock all **61 built-in controller cheats** on a GTA VI story save for PS5. Choose the PS5 profile and the save slot by mission name and timestamp. The app backs up the original slot, applies the unlock and reads the edited slot back from the console to verify it.

**Tested game** · PPSA38500 · 01.002.001 · PS5 firmware 13.60

## Download

| Computer | Desktop app |
| --- | --- |
| Windows x64 | [Download for Windows](https://github.com/Eizovoid/GTA-VI-Early-Cheats/releases/download/v1.0.0/GTA-VI-Early-Cheats-Windows-x64.zip) |
| Mac with Apple silicon | [Download for Mac](https://github.com/Eizovoid/GTA-VI-Early-Cheats/releases/download/v1.0.0/GTA-VI-Early-Cheats-Mac-Apple-Silicon.zip) |

Extract the entire ZIP so the **PS5 Helper** folder stays beside the app. The app opens in your computer’s default browser. The desktop transfer engine and PS5 helper are included. [Release notes and SHA-256 checksums](https://github.com/Eizovoid/GTA-VI-Early-Cheats/releases/tag/v1.0.0)

## Connect your console

Use a homebrew PS5 and a computer on the same local network. The PS5 can stay offline. On the first unlock, the computer downloads the game’s save-format reader and verifies its SHA-256 fingerprint. Your save stays on the PS5 and your computer.

- **Already running PS5Upload?** Enter the PS5’s local IP address and choose **Connect** to reuse your helper.
- **Need the included helper?** Start elfldr and FTP on the PS5, enter its IP and choose **Send session helper**. The app checks the Minion home-screen setting through FTP on port 2121 before sending the bundled ELF to elfldr on port 9021. Once the helper is ready, choose **Connect**. A full reboot ends the helper session. You can send it again when needed. The Minion preference and helper logs can remain on the console.

## Unlock a save

1. In GTA VI, make a spare manual save and close the game.
2. In the desktop app, choose the **PS5 profile**, then the **story slot**. If two slots have the same mission name, check the slot ID and timestamp.
3. Review **Selected save** and click **Back up and unlock this slot**. Wait for the verification result. The app displays the original backup’s location on your computer.
4. Launch GTA and load that slot. Open **Progress → Cheats** to see the combinations. During gameplay, open the in-game phone, hold **L1 + R1**, then enter the displayed D-pad sequence.

The edit marks the 61 cheats and their challenges as unlocked and sets the story unlock flag needed to use them early. Your mission progress stays intact. The shared flag can also expose post-story menus. The game’s usual restrictions during a cheat session still apply.

## Backups and compatibility

Each run creates a backup for the selected profile and slot. It includes the original save image, the inner `SARC` file and a record identifying the slot. To undo an edit, open the same slot in a compatible save manager and restore its original inner file.

- **Windows** · `%LOCALAPPDATA%\GTA VI Early Cheats\Backups`
- **macOS** · `~/Library/Application Support/GTA VI Early Cheats/Backups`

The Mac build was tested against a real PS5. The Windows x64 build was tested under Wine and reproduced the verified save output. Other title IDs, game updates and firmware versions are unverified.

## Credits

- **EizoVoid** · Cheat mapping, early-unlock testing and this desktop release. [GitHub profile](https://github.com/Eizovoid)
- **phantomptr and the PS5Upload contributors** · Console save access, desktop transfer engine and bundled session helper, version 12.6.31. [Upstream release](https://github.com/phantomptr/ps5upload/releases/tag/v12.6.31) · [Corresponding source and build instructions](https://github.com/phantomptr/ps5upload/tree/v12.6.31) · [Upstream license](PS5Upload-LICENSE.txt)
- **alfizari** · The ASAV reader and writer used to open and rebuild GTA VI story files. [Pinned source revision](https://github.com/alfizari/GTA-6-Save-decrypt/tree/ea3b8f4b83cd50c49c253016258994c5e912d7a9)
