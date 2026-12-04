# Mickey’s ABC’s: A Day at the Fair — native recomp

A Windows native static recompilation built with
[pcrecomp](https://github.com/sp00nznet/pcrecomp), with the original shaded
artwork, a Companion launcher, and recomp-launcher installer integration.

**Development preview.** The reference is the artwork and colors in
[this gameplay video](https://www.youtube.com/watch?v=b_kUSpgKZn0). That package
uses `MICKPVGA.EXE`; the different 16-color `MICKEY.EXE` package is not the target.
There is no printed-manual code puzzle at startup.

## Companion preview download

The Windows preview ZIP on the [Releases page](https://github.com/rages4calm/MickeyABCRecomp/releases)
contains the Companion and the build sources. Extract the whole ZIP to a
writable folder, then open `Play.cmd`. Choose your original shaded game folder
or ZIP under **Game files**, press **Apply**, and run **Setup**. Once ready,
press **Play**. You do not need Git for this package.

The preview does not bundle original game files or a precompiled game. The
first setup builds the native executable locally. This remains a development
preview while activity coverage, timing, and expanded widescreen are improved.

## Build and play from source on Windows

1. Install [Git](https://git-scm.com/downloads/win), then obtain the source:
   ```powershell
   git clone --recurse-submodules https://github.com/rages4calm/MickeyABCRecomp.git
   cd MickeyABCRecomp
   ```
2. Bring the original shaded DOS game files. Setup accepts an extracted game
   folder or a ZIP containing `MICKPVGA.EXE`, `SB15.DRV`, and its matching assets.
   This [edition reference](https://www.myabandonware.com/game/mickey-s-abc-s-a-day-at-the-fair-3dr)
   helps identify the package. Its availability is not a redistribution license.
3. Run:
   ```powershell
   .\Setup.cmd "C:\Games\MickeyABC"
   # Or: .\Setup.cmd "C:\Downloads\MickeyABC.zip"
   ```
4. Open `Play.cmd`. The Companion handles settings and starts the native game.

Setup verifies all original assets against `asset-manifest.json`, downloads
checksum-pinned portable build tools into your local app-data cache, translates
the executable to C, and compiles it locally. No system-wide compiler install
is required. The first build needs an Internet connection, several minutes,
and roughly 270 MB of tool downloads, plus a .NET SDK if none is installed.
The game files, generated C, and resulting game executable stay on your machine.

If you already cloned without submodules, run `git submodule update --init --recursive`.
GitHub’s ordinary source ZIP omits submodules; use the recursive clone or the
recomp-launcher installer. Setup rejects a different edition before replacing
an existing imported game folder.

## Controls and settings

Gameplay uses the keyboard, as the original did. Controller support is outside
this project’s scope. Mouse input is used for the native settings menu.

| Key | Action |
|---|---|
| Letters | Original alphabet activities |
| F10 | Native settings menu |
| F11 | Toggle fullscreen |
| Tab | Toggle 1x / 2x game speed |
| Ctrl+M | Toggle mute |
| Ctrl+I | Toggle integer scaling |
| Pause | Pause / resume |
| F12 | Save a timestamped screenshot under `work/screenshots` |

The Companion offers window size, fullscreen, scaling, game speed, mute,
and original-file import/setup. Default presentation preserves the original
4:3 screen shape. Wide windows are supported; **expanded-scene widescreen is
not implemented yet**. The speed control currently changes the shared game/music clock; digitized
voices keep their sample rate. Increasing presentation frame rate does not
invent new original animation frames.

## How this works

`tools/lift_mickey.py` unpacks the supported DOS executable ahead of time,
relocates it, discovers basic blocks, and uses pcrecomp to emit native C.
Calls and returns retain the original 16-bit stack behavior. SDL2 supplies
presentation and keyboard input; native compatibility code supplies the DOS,
BIOS, VGA, PIT, AdLib, and Sound Blaster boundaries. ymfm supplies YM3812 synthesis.

There is no runtime x86 interpreter or JIT fallback. A missing code target or
changed static code stops with a diagnostic and requires a new ahead-of-time
build. Generated game code and original assets are deliberately ignored by Git.

## Validation and current limits

CPU arithmetic/flags tests, compiled-block comparisons against Unicorn, and
DSP/DMA/PCM interrupt regression checks are available. Route smoke tests are
bounded and run with dummy video/audio drivers. A timeout without a missing
code target is not proof that every intended input reached an activity.
Scene changes and captures must be reviewed separately. Full activity coverage,
human audio listening, expanded widescreen, and a clean-machine installer pass
remain release qualification work. See [VALIDATION.md](VALIDATION.md).

## Launchers

`launcher/launcher.json` describes the sp00nznet recomp-launcher installer.
The pinned workflow builds a Windows installer which obtains source and build
tools, asks for your game folder, runs the same setup, and leaves `Play.cmd`.
It opens the Companion when playing. The all-games catalog requires a separate
upstream listing; this repository does not claim it is already listed.

`recomplauncher.json` supplies the separate community RecompLauncher manifest.
The manifest validates against the upstream SDK schema. Managed Companion
preferences use `{data}/companion`; an actual client installation has not yet
been qualified. Neither launcher bundles or
automatically downloads the original game.

## License

Project source: MIT. Third-party credits and licenses: [NOTICE.md](NOTICE.md).
Original game content retains its original rights and is not included.
