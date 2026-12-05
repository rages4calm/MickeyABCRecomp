# Mickey’s ABC’s: A Day at the Fair

A native Windows recompilation of the shaded DOS edition. Start at the original title screen, choose uppercase or lowercase, and explore Mickey’s house and the fair with the keyboard. The game uses the original artwork, recorded voices and FM music. [Original visual reference](https://www.youtube.com/watch?v=b_kUSpgKZn0) · [pcrecomp](https://github.com/sp00nznet/pcrecomp)

[Watch the native PC trailer on YouTube](https://youtu.be/W_qVurVT5i4)

## Download and play

1. Download **MickeyABCRecomp-v0.1.1-Windows-x64.zip** from the [Windows release](https://github.com/rages4calm/MickeyABCRecomp/releases/tag/v0.1.1). Extract the entire ZIP into a writable folder.
2. Open **Play.cmd**. On Companion’s **Game files** page, choose the folder or ZIP from your original copy, then press **Apply**.
3. Press **Setup**. When it finishes, press **Play**. Future launches use the installed game.

**Which original files do I need?** Use the English DOS edition with the shaded artwork. Its game folder contains **MICKPVGA.EXE** and **SB15.DRV**. Supply the whole folder or a ZIP containing it. Setup checks all 102 files and identifies an incompatible edition before replacing an import. The 16-color release with only **MICKEY.EXE** uses different artwork. If you have floppy images rather than an installed folder, follow [Preparing the archival disk images](#preparing-the-archival-disk-images) below.

The release includes Companion and the build sources. It builds the game from your own files on your PC. First setup needs internet access for about 270 MB of checksum-verified tools. A release install works without Git or a system compiler. After setup you can play offline.

## Preparing the archival disk images

The Internet Archive item [Mickey’s ABC: A Day at the Fair IBM PC Floppy Image](https://archive.org/details/000668-MickeysAbcADayAtTheFair), contributed by goodolddays.net, preserves the supported two-disk English edition. Its **7Z** download is named **000668_mickeys_abc.7z**. The files unpacked from these disks match all 102 files checked by this project. This is an archival reference; the listing does not state a redistribution license for the original game.

The download contains disk images, so it needs one preparation step before Companion can import it. If you already have the complete installed game folder, skip this section. [7-Zip](https://www.7-zip.org/) extracts the archive, and [DOSBox Staging](https://www.dosbox-staging.org/) runs the original disk installer. DOSBox is only needed to prepare these disks; the recompilation runs natively afterward.

1. Download the item’s **7Z** file and extract it with 7-Zip. Inside `000668_mickeys_abc` you will find **disk1.img** and **disk2.img**.
2. Create a writable folder such as `C:\MickeyABC-Import`, with two subfolders: `disks` and `drive_c`. Put both `.img` files in `disks`. Leave `drive_c` empty for the installation.
3. Open **DOSBox Staging 0.83 or newer** and enter these commands. Replace the paths if you used another location:

   ```text
   mount c "C:\MickeyABC-Import\drive_c"
   mount a "C:\MickeyABC-Import\disks\disk1.img" "C:\MickeyABC-Import\disks\disk2.img" -t floppy
   a:
   install
   ```

4. Press **Enter** at the welcome screen. On the **Setup** screen, keep **Graphics Mode: VGA** and **Sound: Sound Blaster**, then choose **Install with the above configuration**. Select drive **C** and accept the default **C:\MICKABC** destination. When asked for disk 2, press **Ctrl+F4** to switch the mounted floppy, then **Enter**. Wait for **Installation Complete**, press **Enter**, then close DOSBox Staging.
5. In Windows, open `C:\MickeyABC-Import\drive_c\MICKABC`. The completed folder must include **MICKPVGA.EXE**, **SB15.DRV**, and the game’s other data files. Select this **whole folder** in Companion’s **Game files** page, press **Apply**, then **Setup** and **Play**. You can also ZIP the installed folder and import that ZIP. In RecompLauncher, select the same folder or ZIP in **Easy Setup**.

Import the installed game, rather than the `.7z`, the `.img` files or their `DISK1.CN_` / `DISK2.CN_` containers. Copying the compressed containers into a folder or renaming them to ZIP will not unpack the game. If setup reports missing files, confirm that the original installer finished both disks and that you selected its destination folder. If it reports different checksums, use the supported edition rather than mixing files from different releases. See the [DOSBox Staging storage guide](https://www.dosbox-staging.org/0.83/manual/using-dosbox-staging/storage/) for mounting and swapping disk images.

## Play without a launcher

In PowerShell, open the extracted release folder. Run setup once with your own path. A ZIP works in place of the folder.

```powershell
.\Setup.cmd "D:\Games\Original Mickey ABC"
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
2. Open Mickey’s game page in your Library. Choose your complete installed original folder or ZIP in **Easy Setup**, and press **Set Up**. For archived floppy images, [prepare the installed folder first](#preparing-the-archival-disk-images).
3. Press **Play** to start Mickey directly.

For a manually downloaded release, extract the Windows ZIP from [Releases](https://github.com/rages4calm/MickeyABCRecomp/releases/latest), then open **Settings → Developers** in RecompLauncher, enable **Developer tools**, select **Add a build**, and choose the folder containing `recomplauncher.json`. A build added this way is local; add the newly extracted release folder when changing versions.

Companion remains available through **Play.cmd** in the installation folder. RecompLauncher and Companion share eight settings for this managed installation. RecompLauncher can back up preferences and F12 screenshots. Its retained, verified copy of your game files can rebuild the game after an update. [Launcher instructions](launcher/README.md) · [Official RecompLauncher SDK](https://recomplauncher.com/pc/sdk)

The separate **MickeyABC-Installer-windows-x64.exe** on the release page uses sp00nznet’s installer. Select an extracted original game folder, choose **Build**, then **Play** to open Companion. [sp00nznet recomp-launcher](https://github.com/sp00nznet/recomp-launcher)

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
