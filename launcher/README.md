# Mickey’s ABC’s Companion

## Add the game to RecompLauncher

1. Install [RecompLauncher for Windows](https://recomplauncher.com/get).
2. Open the [Mickey’s ABC’s PC catalog page](https://recomplauncher.com/game/mickeyabcrecomp) and use its RecompLauncher install control to install the game.
3. Open Mickey’s ABC’s in your Library. In **Easy Setup**, select the original **000668_mickeys_abc.7z** download directly (a game ZIP or complete installed folder also works), then run **Set Up**. The game verifies 102 files, builds the native executable and retains the verified originals locally for updates. It automatically unpacks the archived disks. [Supported archival download](../README.md#original-game-download).
4. Press **Play** to start the game directly. The game page offers the same picture, fullscreen, scaling, scrolling, speed, music and mute settings as Companion. For the standalone Companion interface, use **Play.cmd**.

The community client backs up settings and screenshots. The verified game files and compiled build stay in the game installation. When an update needs a different build, Easy Setup can reuse the retained originals.

You can also add a downloaded release manually: extract the **Windows-x64 ZIP** from the [game releases](https://github.com/rages4calm/MickeyABCRecomp/releases), open **Settings → Developers** in RecompLauncher, enable **Developer tools**, select **Add a build**, and choose the extracted folder containing `recomplauncher.json`. RecompLauncher treats a folder added this way as a local build. To change versions, add the newly extracted release folder. [Official PC launcher guide](https://recomplauncher.com/pc/sdk)

The separate **MickeyABC-Installer-windows-x64.exe** on the same release page uses sp00nznet’s installer. Select the extracted original game folder containing `MICKPVGA.EXE`, press **Build**, then use **Play** to open Companion.

## Standalone Companion

Open **Play.cmd**. On first setup, press **Choose download…** and select the original `.7z`, then **Set up game → Play**. You can drop the download onto the setup screen or use an already installed game folder instead. The setup screen shows progress and offers **View setup log** if something fails. Later launches open the normal Companion settings. To choose a different original copy, run `Companion\mickey-abc.Companion.exe --import`.

## Companion development

Uses the shared Companion Launcher SDK 0.3.0. `GameAdapter.cs` supplies asset verification, setup, settings, and the native launch plan. Gameplay uses the keyboard. The adapter exposes only settings implemented by the native runtime.

Run `Setup.cmd` from the project root to build against the pinned SDK source, build the native game, and publish a self-contained Windows Companion under `Companion/`. Open `Play.cmd` afterward. Development build: `dotnet build -c Release` here, using .NET SDK 10 or newer with the pinned Companion source present.

`MICKEY_COMPANION_DATA` selects scratch preferences for tests. Automated page captures run through `tools/hidden_run.py` on a separate invisible desktop; never start the page probe directly on the owner’s desktop. See root `VALIDATION.md` for the actual adapter-to-engine headless probe.

Settings live in the shared SDK’s local application-data directory. Original game files live under `game_data/vga`, separately from Companion preferences. Both remain local. No original game assets or generated game code are included.
