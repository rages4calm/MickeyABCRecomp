# Windows validation

The gameplay checks use the shaded DOS edition containing `MICKPVGA.EXE`. Its 102 original files and all generated game data stay on the testing machine. The reference recording shows the same art, word cards and digitized voices. [Original gameplay video](https://www.youtube.com/watch?v=b_kUSpgKZn0)

## Test isolation

Automated runs use a deadline, below-normal process priority, scripted keyboard events, and silent audio. The full-size letter checks use SDL's software renderer and dummy video driver. Tests that need Windows rendering or real window messages use `tools/hidden_run.py` on a separate invisible desktop, with isolated preferences. The harness never calls `SwitchDesktop`. Audio device tests send samples to a private pipe. Screenshots, WAVs, logs, original assets, generated code and native binaries stay out of Git.

## Alphabet activities and readable signs

The original executable has 82 direct calls that pass text to its word-card routine. They reference 72 distinct activity words, plus the blank, pause and demo cards. An ordinary first visit to each house or fair letter exposes 52 words. A four-turn cycle, Mickey's location, and letter case select additional activities.

| Mode | House and fair starting routes | Additional distinct words | Reachable activity vocabulary |
|---|---:|---:|---:|
| Uppercase | 52 | 20 | 72 |
| Lowercase | 52 | 18 | 70 |

The original uppercase and lowercase selections store different values at `DS:7022`. Its M and P handlers check this flag at `0110:125B` and `0110:12F8`. On matching turns the uppercase game can choose MICKEY and PLUTO. The lowercase game shows mirror and plant. Paired runs checked both substitutions against the actual rendered glyphs.

Run from a prepared checkout with the supported game imported. Use a fresh output directory per command.

```powershell
foreach ($case in 'upper','lower') {
    python tools/smoke_activities.py --area all --jobs 3 --widescreen --rendered --speed 1 --letter-case $case --output "work/letters-$case"
    python tools/review_activity_words.py "work/letters-$case"
    python tools/check_activity_variants.py --jobs 3 --case $case --output "work/variants-$case"
    python tools/playthrough.py --case $case --output "work/tour-$case"
}
```

The starting routes wake Mickey, verify the house or fair by matching an original background, and wait for the original input loop before pressing the target key. Each receipt records BIOS consumption, completion, renderer width, and missing-target diagnostics. The word reviewer rebuilds the expected sign privately from the imported font, including caps, shadow, individual glyph anchors, and spacing. It compares the pixels on 1280×720 SDL captures and retains a full-size picture for each verified word. The contextual routes also record the text selected by the original sign routine and check the lowercase substitutions on the exact input turns.

All 104 independent starting routes completed at 1× with zero missing static targets and zero gameplay fallbacks. The reviewer checked 555 post-input pictures and found 377 complete, pixel-exact word-sign frames covering every starting route. It found zero split signs, altered glyphs or scaling errors. The median per-route mean SDL software rendering cost was 1.167 ms per frame, with a maximum of 1.471 ms.

All 20 additional uppercase words and all 18 additional lowercase words also passed at 1× and 4×. At 1× every reachable word in the table was selected by normal gameplay and verified on a complete, full-size sign. The checks also verified the lowercase replacement signs on the same input turns as the two uppercase character names.

The continuous tours played all house and fair letters at 1× in one process per case. They woke Mickey, played the house activities, traveled to the fair, returned home from the entrance, re-entered the fair, and finished its alphabet. Both passed 54 keyboard acknowledgements and completions, expected area transitions, expanded scenery, and non-silent audio for every activity. The uppercase recording ran 581.177 seconds and the lowercase recording ran 599.587 seconds. The game delivered 3,445,504 and 3,433,984 digitized source samples respectively, with zero clipped output samples during activities.

## Picture and timing

Widescreen uses a 426×200 original-art view outside and a 392×184 view inside. The current floor fills the indoor height, the complete sign remains visible, and the original 320 center columns retain Mickey's proportions. Setup decodes the indoor scenery from the player's own files. The compositor selects the resident room panels throughout camera movement. A 50 ms diagnostic checked 18 intermediate camera positions on the descent and 20 on the ascent. Every added side pixel across the 72×184 side area matched the imported panel data at independently measured camera coordinates. A separate descent sampled all 20 intermediate positions and also matched. A Windows renderer run exercised W/D/L/K on the invisible desktop in 43.419 seconds, with 2,507 expanded frames and zero active-gameplay fallbacks.

```powershell
python tools/check_floor_scroll.py --exe Game/MickeyABC.exe --output work/pole-check
```

VGA register readback and plane-latch tests cover the original drawing operations used for letters and sprites. A Windows 1080p DXGI capture on the release candidate measured 1,245 presentation intervals at 59.965 frames per second. The median interval was 16.678 ms, the 95th percentile was 17.663 ms and the 99th percentile was 17.945 ms. A person's experience on a physical display remains a separate check.

The fast-scrolling option shortens waits during camera movement while keeping the original music and speech clocks. At 1× a W/R comparison took 24.126 seconds at original transition speed and 23.146 seconds with faster scrolling. Both paths made 2,786 bitmap calls and retained the 13,888 Hz PCM source rate. The separate game-speed option changes the game and music clock.

## Sound and keyboard controls

Previously the host could insert a short silence every time the guest refilled a 256-sample Sound Blaster block. The corrected mixer keeps a short reserve for adjacent DMA blocks, preserves genuine pauses, and interpolates the original 8-bit samples at 44.1 kHz. The original speaker, FM and PCM signals remain independently testable.

On the spoken word RADIO, normalized waveform correlation with the original decoded voice improved from 0.413 to 0.998 with FM off. The corrected normal mix measured 0.996. For the same utterance, energy at 10–15 kHz relative to 0.4–6.5 kHz was approximately −34.0 dB in the corrected mix, −33.9 dB in a recording of the unmodified program under DOSBox Staging, and −34.9 dB in the reference video. The greeting and WINDOW each exceeded 0.99 correlation with their decoded source. A separate effect follows the word RADIO in the original program. A three-second voice-only pause contained exactly 132,300 zero-valued samples. The owner listened to the corrected radio sample and approved it.

```powershell
foreach ($volume in 0,50,100) {
    python tools/audio_device_probe.py --music-volume $volume --output "work/audio-device-$volume"
}
python tests/keyboard_qol.py --output .local/keyboard-controls
```

The device probe plays W/R through the Windows SDL renderer and actual SDL audio output queue. Its disk driver writes to a clock-paced local pipe, which captures the output without a speaker. At 0%, 50% and 100% music, all 103 tested non-silent waveform windows arrived byte-for-byte in order. There was no queue reset or clipped sample in these runs. A music-only section dropped approximately 6 dB at half level, and the spoken greeting stayed within 0.02 dB across the three settings. These are digital output measurements. The owner’s listening check covers the radio excerpt.

An occasional dropped key was traced to the original idle input loop. A letter arriving after the loop sampled the keyboard could be discarded by its subsequent queue drain. A deterministic regression delivers all 52 uppercase and lowercase ASCII letters in that interval and verifies each reaches the next prompt exactly once. It also checks the other original drain callers, nonletters and input order.

On the corrected runtime, a full Windows keyboard tour in each case accepted all 54 posted letters exactly once and reached all 55 prompts. The uppercase session took 586.539 seconds and the lowercase session took 604.741 seconds. Both exited normally, with zero clipped audio samples and zero widescreen fallback frames. A separate repeat of all 104 starting routes at 1× matched every full-sized word card.

The Windows keyboard test posts messages solely to the test game's window. It checks F2 before and during an activity, coalescing repeated requests, F10 menu navigation, the rendered music percentage after pressing Left, and resuming with F2.

## CPU and native regressions

```powershell
$env:PATH=(Resolve-Path Game).Path+';'+$env:PATH
$env:SDL_VIDEODRIVER='dummy'
$env:SDL_AUDIODRIVER='dummy'
ctest --test-dir .local/player-build --output-on-failure
python tools/verify_blocks.py
```

Use CTest from the downloaded portable CMake toolchain if needed. Nine suites cover arithmetic and flags, Sound Blaster, PIC, PIT, memory hooks, widescreen composition, isolated camera waits, VGA operations and keyboard input timing. The 125 Sound Blaster checks cover sample order through delayed IRQ service, true gaps, fractional-rate output, DSP reset, direct DAC, and resume after exhaustion. All 96 deterministic compiled blocks agreed with Unicorn for defined flags, registers, memory, and control flow. I/O, REP, undefined flags and unsupported reference stack-wrap cases are excluded from that comparison.

## Installation and launchers

```powershell
dotnet run --project tests/CompanionProbe -- .local/companion-check
python tools/hidden_run.py --output .local/companion-pages --timeout 25 -- Companion/mickey-abc.Companion.exe --smoke-test .local/companion-pages/pages
python tests/managed_install.py path/to/player-package.zip path/to/original-game.zip .local/managed-check
python tests/direct_launch.py ".local/direct launch check"
```

The Windows cold-profile test used an empty portable tool cache and an operating-system-only PATH. It downloaded five pinned tools, imported 102 files and reached a native title capture with 127 colors. The published 0.1.0 standalone installer also finished on a fresh profile with an empty NuGet cache. It downloaded six portable tools including .NET, built Companion and the native game from the tagged commit, and reached the same 127-color native title in 107.2 seconds. These checks used private original files on the development host.

Managed installation uses the release manifest's preparation and launch commands. With both a privately supplied original ZIP and an extracted folder, tests of the 0.1.0 package verified all 102 retained files, matched the native title picture by hash, and observed a configured 1.5× speed. A second preparation preserved the build outputs. After the input ZIP was removed, preparation repaired a deliberately missing indoor atlas from the retained import.

The direct-launch process test started the raw EXE, Play.cmd and managed CLI from an unrelated folder, matched the original shaded title through all three paths, and confirmed that stopping the managed process closed its native game.

A disposable hosted Windows runner independently exercised community RecompLauncher 0.95.0-beta.1. The actual client recognized the folder/ZIP inputs and eight game settings. All eight settings changed via the client and appeared with their correct types in Companion's preferences, preserving an unrelated key. The client backed up a screenshot and settings, then restored both byte-for-byte after deliberate changes. Companion rejected a synthetic invalid ZIP with the game's required-executable message and kept the game unprepared. The run also rendered all six Companion pages and passed 217 CPU self-checks. No original game files were sent to the runner. [Hosted test of the published 0.1.0 download](https://github.com/rages4calm/MickeyABCRecomp/actions/runs/47447072460)

The public version 0.1.0 Windows ZIP is 53,824,791 bytes. Its SHA-256 is `8c6eaa001ff56d6f4fe5fa7800d647eb51da2291f0aebc06e1bdf7c05ccc8f65`. An anonymous download matched the locally tested archive. A fresh extraction built the game from the original folder and passed all nine native suites and 96 compiled-block comparisons. The raw executable, Play.cmd and managed CLI all produced the reviewed title from a different working folder. [Release and checksums](https://github.com/rages4calm/MickeyABCRecomp/releases/tag/v0.1.0)

## Automatic archival import (0.1.2)

Version 0.1.2 changes setup and the launcher's first-run flow. Its native gameplay code is unchanged. Tests ran silently with dummy audio/video, with Windows Forms isolated through `tools/hidden_run.py`.

The supported Internet Archive `000668_mickeys_abc.7z` was imported directly, without running its DOS installer or installing 7-Zip. All 102 decoded files match the manifest and the files produced by an independent run of the original two-disk installer. A ZIP of both floppy images, an installed-game ZIP, and a folder of the images also passed the importer. Five authored parser regression tests cover the reference DCL stream, truncated input and output limits, FAT12 chains, incomplete installer containers, duplicate archive names, oversized entries, archive path handling and preservation of existing files after a rejected import.

```powershell
python tests/original_media.py
```

For the optional private comparison, add `--archive PATH_TO_7Z --installed PATH_TO_ORIGINAL_DOS_INSTALL`. Original bytes are not test fixtures and are never sent to the hosted runner.

The actual first-run Windows Form was rendered and reviewed. Automated success and invalid-ZIP runs exercised its setup button, preserved an existing music-volume preference and verified the Play/error states and setup-log link. The successful form used the portable embedded Python, catching and fixing its isolated module-search-path requirement. These are real Forms tests on an invisible desktop, rather than screenshots of a substitute interface.

A fresh extraction of the 0.1.2 candidate ZIP used an empty tool cache and the release manifest's exact preparation/start commands. It accepted the original `.7z` under a filename containing spaces, retained all 102 verified files, built the native executable and matched the shaded title's reviewed pixel hash. Repeated setup preserved the outputs. After removing the source archive, a deliberately missing indoor atlas was repaired from the retained import. Configured 1.5× speed reached the native process. The first-run form and this managed-install check cover different entry points.

The [hosted Windows client check for automatic archive import](https://github.com/rages4calm/MickeyABCRecomp/actions/runs/47530459589) passed with community RecompLauncher 0.95.0-beta.1. It confirmed both `.7z` and `.zip` in the actual Easy Setup file selection, all eight settings, backup/restore, the invalid-input error, rendered Companion pages and an empty portable tool cache. The hosted check uses authored invalid input; the successful original-game import stays private on the development host.

## RecompLauncher opens Companion

The release manifest's start command now opens Companion instead of the game, and its separate settings list is gone. On an invisible desktop with silent drivers, the manifest's program and arguments opened Companion's window with `RECOMPLAUNCHER=1`. Pressing its real Play button started the game with existing preferences in the client's `{data}` folder, and the preferences file stayed byte-for-byte the same. The RecompLauncher client itself was not run for this change, and earlier sections describe the previous direct launch.

## Publication

Inspect the staged file list and run `python tools/pcrecomp/tools/audit_repo.py .` before publishing. The release packager checks paths and original file hashes and records the source commit and ZIP checksum. Players supply the shaded original game and build their native executable locally. Automated keyboard tours, picture comparisons and the owner's audio review cover different parts of the experience. An entire playthrough by a person on a physical display remains unverified.
