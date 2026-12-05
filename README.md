# Mickey’s ABC’s: A Day at the Fair

A native Windows recompilation of the shaded DOS edition. Start at the original title screen, choose uppercase or lowercase, and explore Mickey’s house and the fair with the keyboard. The game uses the original artwork, recorded voices and FM music. [Original visual reference](https://www.youtube.com/watch?v=b_kUSpgKZn0) · [pcrecomp](https://github.com/sp00nznet/pcrecomp)

[Watch the native PC trailer on YouTube](https://youtu.be/W_qVurVT5i4)

## Download and play

1. Download the [Windows game package](https://github.com/rages4calm/MickeyABCRecomp/releases/download/v0.1.2/MickeyABCRecomp-v0.1.2-Windows-x64.zip) and use Windows’ **Extract All** to put it in a writable folder.
2. Download the [original game archive (7Z)](https://archive.org/download/000668-MickeysAbcADayAtTheFair/000668_mickeys_abc.7z) from Internet Archive. Leave that file as downloaded. [Archival source listing](https://archive.org/details/000668-MickeysAbcADayAtTheFair).
3. Open **Play.cmd**, press **Choose download…**, select the `.7z`, then press **Set up game**. When it finishes, press **Play**.

You can also drop the download onto the setup screen. Setup automatically unpacks both disks, verifies the original files and builds the native game. First setup needs internet access for about 270 MB of verified build tools. After that, play offline. Future launches open Companion with your saved settings.

**Using RecompLauncher?** Install from the [Mickey’s ABC’s PC catalog page](https://recomplauncher.com/game/mickeyabcrecomp), select the same `.7z` in **Easy Setup**, then **Set Up → Play**. The manual disk installation steps from older releases are no longer needed in **0.1.2 or newer**.

## Original game download

The [Internet Archive floppy-image item](https://archive.org/details/000668-MickeysAbcADayAtTheFair), contributed by goodolddays.net, contains the supported two-disk English edition. Choose its **7Z** download, **000668_mickeys_abc.7z**. Automatic extraction produces the same 102 files as the original DOS installer. No separate 7-Zip or DOSBox installation is needed.

Already have the game installed? Use **Use a game folder…** instead, or select a ZIP of your complete installed copy. A ZIP containing both original floppy images also works. To reopen the file picker later, run `Companion\mickey-abc.Companion.exe --import`.

<details>
<summary>Edition checks and setup help</summary>

The shaded English edition contains **MICKPVGA.EXE**, **SB15.DRV** and the rest of its data files. Setup checks all 102 files before replacing an existing import. The older 16-color release with only **MICKEY.EXE** uses different artwork and is incompatible. Supplying just an executable or mixing editions will not work.

If setup fails, check that the download finished and retry with the complete **000668_mickeys_abc.7z**. First setup needs an internet connection for its build tools. Use **View setup log** on the setup screen for details; the log is saved as `.local/setup.log` in the extracted project folder.

The Archive link is an archival reference; its listing does not state a redistribution license for the original game. The release contains the project sources and Companion. Original game content is imported locally from the player’s selected copy.

</details>

## Play without a launcher

In PowerShell, open the extracted release folder. Run setup once with your own path. The original `.7z` download, a ZIP or an installed game folder works.

```powershell
.\Setup.cmd "C:\Users\YourName\Downloads\000668_mickeys_abc.7z"
.\Play.cmd --no-launcher --widescreen --fullscreen --music-volume 50
```

That Play command starts **Game\MickeyABC.exe** directly. You can also start the native executable yourself or create a shortcut to it. Keep it inside the installed folder with its DLLs and generated data. For the original picture and scrolling speed, for example:

```powershell
.\Game\MickeyABC.exe --no-launcher --original --windowed --window 960x720 --slow-transitions
.\Game\MickeyABC.exe --help
```

To skip Companion even during setup, run the included build script directly:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\setup.ps1 -Game "D:\Backups\Mickey ABC.zip" -SkipLauncher
```

| Native option | Effect |
|---|---|
| `--widescreen`, `--original` | Expanded scenery or the original 4:3 view |
| `--fullscreen`, `--windowed`, `--window 1280x720` | Set the starting display mode and window size |
| `--fast-transitions`, `--slow-transitions` | Shorter camera moves or original transition timing |
| `--speed 1` | Set animation and music speed, from 0.5 to 4. Voices keep their original playback rate |
| `--music-volume 50` | Set FM music independently of recorded speech and effects. Allowed levels: 0, 25, 50, 75 or 100 |
| `--mute`, `--sound` | Toggle all audio |
| `--integer`, `--fractional` | Whole square pixels or a fitted picture with the DOS display proportions |

Direct native launches use game defaults plus the options you pass. To reuse **saved Companion settings** without opening its window, run `Companion\mickey-abc.Companion.exe --no-launcher`. Options after that switch override the saved values for that run.

## RecompLauncher and the PC catalog

The game is available in the [RecompLauncher PC catalog](https://recomplauncher.com/game/mickeyabcrecomp), with its icon, native gameplay screenshots, Easy Setup and all eight settings. [Download RecompLauncher for Windows](https://recomplauncher.com/get).

To install from the catalog:

1. Open the [Mickey’s ABC’s catalog page](https://recomplauncher.com/game/mickeyabcrecomp) and use its RecompLauncher install control to open the Windows launcher and install the game.
2. Open Mickey’s game page in your Library. Select your original `.7z` download in **Easy Setup**, and press **Set Up**. ZIPs and complete installed game folders also work; disk images inside archives are unpacked automatically.
3. Press **Play** to start Mickey directly.

For a manually downloaded release, extract the Windows ZIP from [Releases](https://github.com/rages4calm/MickeyABCRecomp/releases/latest), then open **Settings → Developers** in RecompLauncher, enable **Developer tools**, select **Add a build**, and choose the folder containing `recomplauncher.json`. A build added this way is local; add the newly extracted release folder when changing versions.

Companion remains available through **Play.cmd** in the installation folder. RecompLauncher and Companion share eight settings for this managed installation. RecompLauncher can back up preferences and F12 screenshots. Its retained, verified copy of your game files can rebuild the game after an update. [Launcher instructions](launcher/README.md) · [Official RecompLauncher SDK](https://recomplauncher.com/pc/sdk)

<details>
<summary>Alternative installer for an already installed original copy</summary>

The separate **MickeyABC-Installer-windows-x64.exe** uses [sp00nznet’s installer](https://github.com/sp00nznet/recomp-launcher). It asks for an extracted original game folder: choose **Build**, then **Play** to open Companion. For direct import of the archival `.7z`, use the recommended Windows game package above or RecompLauncher’s Easy Setup.

</details>

## During play

| Key | Action |
|---|---|
| A–Z | Play a letter activity. Some words depend on location, earlier choices and letter case |
| F2 | Repeat the last letter at Mickey’s next prompt |
| F10 | Open settings. Use arrows and Enter, or the mouse |
| F11 | Toggle fullscreen |
| Tab | Switch between 1× and 2× speed |
| Ctrl+T | Switch camera moves between original and faster timing |
| Ctrl+M | Mute or restore sound |
| Ctrl+I | Toggle integer scaling |
| Pause | Pause or resume |
| F12 | Save a screenshot to `work/screenshots` |

F2 also works during an animation. Repeated presses queue a single replay. To hear Mickey over the music, use **F10 → Music volume → Left/Right**, or save the level on Companion’s Audio page.

Expanded widescreen shows more of the fair and the **current indoor floor**. Mickey keeps his proportions. The camera follows him between floors, the added scenery comes from the imported room artwork, and the entire original word banner stays on screen. The title and case selection retain their 4:3 composition. The display targets 60 Hz while the original artwork keeps its authored animation timing.

## Build from source

```powershell
git clone --recurse-submodules https://github.com/rages4calm/MickeyABCRecomp.git
cd MickeyABCRecomp
.\Setup.cmd "C:\Games\Original Mickey ABC"
.\Play.cmd
```

For an existing clone, use `git submodule update --init --recursive`. The Windows release ZIP includes both pinned dependencies. GitHub’s automatic source archives omit them. Building Companion from source also needs .NET 10, which setup can download.

The build unpacks and relocates the supported DOS executable, discovers its basic blocks and uses pcrecomp to translate them into C ahead of time. Native code supplies the DOS, BIOS, VGA, PIT and Sound Blaster interfaces. SDL2 presents frames and collects keyboard input. ymfm synthesizes the original AdLib music. An unknown target stops with a diagnostic. There is no runtime x86 interpreter or JIT.

## Screenshots

Captured from the native Windows recompilation at 1280×720.

![Original shaded title screen](docs/screenshots/title.png)

![Mickey’s house in expanded widescreen, showing the complete lowercase radio sign](docs/screenshots/house-radio.png)

![The fair in expanded widescreen, showing the complete uppercase RIBBON sign](docs/screenshots/fair-ribbon.png)

## What has been tested

Across the house and fair, all 104 basic A–Z routes completed in uppercase and lowercase. Contextual routes bring the total to **72 distinct uppercase words and 70 lowercase words**. The original lowercase M and P activities display *mirror* and *plant* on turns that display *MICKEY* and *PLUTO* in uppercase. Tests check rendered word shapes as well as the game accepting each input and returning to its next prompt.

The Radio voice was compared with the original DOS recording and the owner listened to the fix. Windows presentation, native CPU comparisons, real launcher checks, and the limits of those tests are documented in [VALIDATION.md](VALIDATION.md).

Project source is MIT licensed. The original game is supplied by the player and retains its original rights. [Third-party credits and licenses](NOTICE.md)
