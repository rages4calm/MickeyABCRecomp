# Mickey’s ABC’s: A Day at the Fair — native recomp

A Windows native static recompilation built with [pcrecomp](https://github.com/sp00nznet/pcrecomp), preserving the shaded artwork and colors in [the owner's reference video](https://www.youtube.com/watch?v=b_kUSpgKZn0).

Includes expanded widescreen, faster screen transitions, native FM and digitized sound, and a Companion launcher. There is no printed-manual code puzzle at startup. **Development preview:** see the validation limits below.

## Download and play

1. Download the **Windows-x64 preview ZIP** from [Releases](https://github.com/rages4calm/MickeyABCRecomp/releases). Extract the entire ZIP to a writable folder and open **Play.cmd**.
2. In Companion, choose your original game folder or ZIP under **Game files**, then press **Apply**.
3. Run **Setup**. It verifies your files and builds the native game locally. Press **Play** when ready.

Use the shaded edition containing **MICKPVGA.EXE**, **SB15.DRV**, and their matching assets. The different 16-color **MICKEY.EXE** package is not supported by this visual target. This [edition reference](https://www.myabandonware.com/game/mickey-s-abc-s-a-day-at-the-fair-3dr) helps identify the files; availability does not grant redistribution rights. You must supply the original files.

The preview ZIP includes Companion and the complete pinned build sources. **Git is not required.** It contains no original game assets, generated game code, or precompiled game executable. First setup needs an Internet connection and several minutes; it downloads about 270 MB of checksum-pinned portable build tools, plus a .NET SDK if building Companion from source without one. No system-wide compiler installation is required.

To update, extract a new preview into a new folder, select your original files again, and run Setup. Keep the previous folder until the new build works. Original files and Companion preferences remain local.

## Build from source

Install [Git](https://git-scm.com/downloads/win), then:

```powershell
git clone --recurse-submodules https://github.com/rages4calm/MickeyABCRecomp.git
cd MickeyABCRecomp
.\Setup.cmd "C:\Games\MickeyABC"
# A ZIP path also works:
# .\Setup.cmd "C:\Downloads\MickeyABC.zip"
.\Play.cmd
```

If you already cloned without submodules, run `git submodule update --init --recursive`. GitHub's automatic source ZIP omits dependencies; use the release preview ZIP or a recursive clone. Setup rejects a different game edition before replacing the active import, and verifies all 102 required files against `asset-manifest.json`.

## Controls and settings

Gameplay uses the keyboard. Mouse input operates the native settings menu. Controller support is outside this project's scope.

| Key | Action |
|---|---|
| Letters | Original alphabet activities |
| F2 | Repeat the last letter when Mickey is ready |
| F10 | Settings menu |
| F11 | Toggle fullscreen |
| Tab | Toggle 1x / 2x game speed |
| Ctrl+M | Toggle mute |
| Ctrl+I | Toggle integer scaling |
| Ctrl+T | Toggle faster scrolling transitions |
| Pause | Pause / resume |
| F12 | Timestamped screenshot in `work/screenshots` |

**Practicing a word.** Press **F2** while a letter is playing or after it finishes. Mickey takes that letter again at his next prompt in the current area. Multiple presses during one animation request one repeat. The F10 menu shows which letter F2 will repeat.

**Hearing Mickey over the music.** In Companion, choose **Audio → Music volume** and press **Apply** to save your preferred mix. During play, open F10, highlight **Music volume**, and use Left or Right. Five levels run from off to the original 100%. Digitized voices and sound effects keep their original level.

**Expanded widescreen** shows additional original scenery at 16:9. Indoor views show only the current floor, cropping the 16-pixel neighboring-floor strip and narrowing the added sides proportionally. All original 320 columns and character proportions are preserved. Side artwork comes from the imported game's resident tiles and bitmap draws. Titles and case selection remain 4:3. Turn it off for the original viewport. F10 cycles picture modes during play. Optional integer scaling uses square pixels.

**Faster scrolling transitions** shortens frame waits after camera movement without changing music or voice rates. Stationary frames retain their original pacing. The separate **Game speed** setting changes animation and music timing; digitized voices retain their original sample rate. Presentation targets 60 Hz while retaining the original animation frames.

Letter banners and sprites use the original artwork. Correct VGA register readback and latch operations fix the broken-looking letters and striped sprites seen in earlier development captures. Nearest-neighbor scaling preserves pixel edges.

## How this works

`tools/lift_mickey.py` unpacks the supported executable ahead of time, relocates it, discovers native basic blocks, and uses pcrecomp to emit C. Calls and returns preserve the original 16-bit stack behavior. SDL2 supplies presentation and keyboard input. Native compatibility code supplies DOS, BIOS, VGA, PIT, AdLib, and Sound Blaster boundaries; ymfm supplies YM3812 synthesis.

There is **no runtime x86 interpreter or JIT fallback**. Missing static targets or changed code stop with a diagnostic and require a new ahead-of-time build. Generated translations, original assets, and game executables stay ignored by Git.

## Validation and limits

All 26 house and 26 fair letter routes completed in uppercase and lowercase with expanded view: **104 acknowledged and completed routes**, verified destination scenes, and no missing static targets. The harness waits for the original input loop, verifies actual keyboard consumption, and waits for the game to return. Older fixed-delay scans could lose inputs and are superseded.

Eight native regression suites and 96 deterministic compiled-block comparisons against Unicorn pass. Native title, house, fair and letter banners are visually reviewed separately from route coverage. Companion setup and launch are checked through its actual adapter; six pages are captured on an invisible Windows desktop. Routine automation uses silent dummy drivers and sends no physical input. See [VALIDATION.md](VALIDATION.md) for reproducible checks and evidence boundaries.

Human audio listening, a full manual playthrough, exhaustive animation review, physical GPU/display validation, and clean-machine installation remain unqualified. Automated completion does not prove every frame or sound is perfect.

## Launchers

Companion handles original-file import, local setup, settings, and Play. `launcher/launcher.json` also supports the separate [sp00nznet recomp-launcher](https://github.com/sp00nznet/recomp-launcher) installer, built through a pinned upstream workflow.

`recomplauncher.json` validates against the [community RecompLauncher SDK](https://github.com/elripalda/RecompLauncher-SDK). It launches Companion and stores managed preferences under `{data}/companion`. An actual community client installation and either public catalog listing are not claimed. Neither launcher automatically downloads the original game.

## License

Project source: MIT. Third-party credits and full licenses: [NOTICE.md](NOTICE.md) and `licenses/`. Original game content retains its original rights and is not included.
