# Mickey’s ABC’s Companion

## Add the game to RecompLauncher

1. Download the **Windows-x64 ZIP** from the [game releases](https://github.com/rages4calm/MickeyABCRecomp/releases) and extract it to a writable folder.
2. In the community RecompLauncher, open **Settings → Developers** and enable **Developer tools**. Select **Add a build** and choose the extracted folder containing `recomplauncher.json`.
3. Open Mickey’s ABC’s in your Library and press **Play**. Companion opens. Choose your original game folder or ZIP, press **Apply**, run **Setup**, then press **Play** in Companion.

RecompLauncher treats a folder added this way as a local build. To change versions, add the newly extracted release folder. [Community launcher guide](https://recomplauncher.com/sdk)

The separate **MickeyABC-Installer-windows-x64.exe** on the same release page uses sp00nznet’s installer. Select the extracted original game folder containing `MICKPVGA.EXE`, press **Build**, then use **Play** to open Companion.

## Companion development

Uses the shared Companion Launcher SDK 0.3.0. `GameAdapter.cs` supplies asset

verification, setup, settings, and the native launch plan. Gameplay uses the

keyboard. The adapter exposes only settings implemented by the native runtime.

Run `Setup.cmd` from the project root to build against the pinned SDK source, build the native

game, and publish a self-contained Windows Companion under `Companion/`.

Open `Play.cmd` afterward. Development build: `dotnet build -c Release` here,

using .NET SDK 10 or newer with the pinned Companion source present.

`MICKEY_COMPANION_DATA` selects scratch preferences for tests. Automated page

captures run through `tools/hidden_run.py` on a separate invisible desktop;

never start the page probe directly on the owner’s desktop. See root

`VALIDATION.md` for the actual adapter-to-engine headless probe.

Settings live in the shared SDK’s local application-data directory. Original

game files live under `game_data/vga`, separately from Companion preferences.

Both remain local. No original game assets or generated game code are included.
