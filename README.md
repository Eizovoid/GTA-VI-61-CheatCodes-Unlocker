# GTA VI 61 CheatCodes Unlocker

Unlock all **61 built-in controller cheats** on your own GTA VI story save for PS5. The app backs up the slot you choose before applying the unlock.

**Run the unlocker once per story save.** All 61 cheat codes stay unlocked in that save. The next time you play, even after a PS5 reboot, just launch GTA VI and load that save. You can leave the unlocker closed.

## Download

[Windows x64](https://github.com/Eizovoid/GTA-VI-61-CheatCodes-Unlocker/releases/download/v1.0.1/GTA-VI-Early-Cheats-1.0.1-Windows-x64.zip) · [Mac with Apple silicon](https://github.com/Eizovoid/GTA-VI-61-CheatCodes-Unlocker/releases/download/v1.0.1/GTA-VI-Early-Cheats-1.0.1-Mac-Apple-Silicon.zip) · [Python for Windows, macOS, Linux or Android (Termux)](https://github.com/Eizovoid/GTA-VI-61-CheatCodes-Unlocker/releases/download/v1.0.1/GTA_VI_Early_Cheats.py)

## How to use

1. In GTA VI, make a **spare manual save**, then close the game.
2. Make sure **elfldr** and **FTP** are running on your PS5.
3. Extract the entire desktop ZIP and open **GTA VI Early Cheats**, or run the Python file using the instructions below. The app opens in your browser.
4. Enter your **PS5’s IP address**. If the helper is running, click **Connect**. Otherwise, click **Send session helper** to start it and connect automatically. When the profiles appear, choose yours, select the spare slot by mission name and timestamp, and click **Back up and unlock this slot**.
5. After verification, launch GTA VI and load that slot. Find a code under **Progress → Cheats**. Back in gameplay, open the in-game phone, hold **L1 + R1**, and enter the displayed D-pad sequence.

### Run the Python edition

On Windows, run `py GTA_VI_Early_Cheats.py`. On macOS or Linux, run `python3 GTA_VI_Early_Cheats.py` from the download folder. Use Python 3.9 or newer.

On **64-bit Android**, save the Python file in **Downloads** and run this in Termux:

```sh
pkg install python
termux-setup-storage
python ~/storage/downloads/GTA_VI_Early_Cheats.py
```

Allow storage access and accept the one-time library setup when prompted. The phone handles the connection itself.

## Saving missions with cheats active

After unlocking the codes, you can also enable **Mission AutoSaves with Cheats** in PS Patch System to keep story progress when you use a cheat. Choose the standalone XML for your installed game version. [01.002.001 XML](https://github.com/Eizovoid/gta-vi-ps5-patches/blob/main/Mission%20AutoSaves%20with%20Cheats/PPSA38500.xml) · [01.002.002 XML](https://github.com/Eizovoid/gta-vi-ps5-patches/blob/main/01.002.002/Mission%20AutoSaves%20with%20Cheats/PPSA38500.xml) · [Downloads and setup](https://github.com/Eizovoid/gta-vi-ps5-patches#mission-autosaves-with-cheats)

## Compatibility

Tested on **PPSA38500 · game 01.002.001 · PS5 firmware 13.60**. First use may download verified components on your computer or phone. The session helper stops at a full reboot. The save keeps its mission progress, though the unlock can also expose some post-story menus.

## Credits

- **EizoVoid** — cheat mapping and gameplay testing. [GitHub](https://github.com/Eizovoid)
- **phantomptr and the PS5Upload contributors** — transfer engine and console helper. [12.6.31 source](https://github.com/phantomptr/ps5upload/tree/v12.6.31) · [13.0.3 release](https://github.com/phantomptr/ps5upload/releases/tag/v13.0.3) · [License](PS5Upload-LICENSE.txt)
- **alfizari** — GTA VI save-format reader and writer. [Source](https://github.com/alfizari/GTA-6-Save-decrypt/tree/ea3b8f4b83cd50c49c253016258994c5e912d7a9)
