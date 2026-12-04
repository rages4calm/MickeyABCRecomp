# Validation

Tests must not interfere with the owner's desktop. Routine native runs use
both SDL dummy drivers, time limits, scripted keyboard input, captured files,
and retained logs under ignored `work/` or `.local/` paths.

Real Companion rendering uses `tools/hidden_run.py`. It creates a separate
Windows desktop, never switches the input desktop, supplies scratch settings,
and records isolation details. No physical mouse, keyboard, or controller
input is used. Other projects are read-only references.

## CPU and sound

```powershell
$env:PATH=(Resolve-Path Game).Path+';'+$env:PATH
$env:SDL_VIDEODRIVER='dummy'
$env:SDL_AUDIODRIVER='dummy'
# Use ctest from the portable CMake toolchain if not on PATH.
ctest --test-dir .local/player-build --output-on-failure
python tools/verify_blocks.py
```

The CPU self-test covers arithmetic and flags (217 checks). The native block
probe compares 96 deterministic compiled blocks against Unicorn x86-16,
including registers, defined flags, memory, and control flow. It excludes I/O,
REP, undefined-flag cases, and 16-bit stack-wrap cases Unicorn does not model
correctly. Sound Blaster checks cover DSP reset, DMA sample order including the
last sample, and one-shot IRQ delivery. PIC regression checks cover masks, fixed priority,
and EOI, preventing delivery of the same IRQ before it is acknowledged.
These are not whole-game proofs.

## Actual Companion launch

```powershell
dotnet run --project tests/CompanionProbe -- .local/companion-probe-fresh
python tools/hidden_run.py --output .local/ui-probe-fresh --timeout 25 -- Companion/mickey-abc.Companion.exe --smoke-test .local/ui-probe-fresh/pages
```

The launch probe saves and reloads actual adapter settings, obtains its real
launch plan, runs the native executable with dummy drivers and a three-second
limit, checks the original executable hash is unchanged, and captures the
title. The rendered-page probe captures all six Companion pages on a separate
desktop. The output directories must be fresh.

## Route and visual qualification

`tools/smoke_activities.py` is a development route scanner, not a completion
certificate. Its scripted input timing must be checked against captured scenes.
The initial house/fair scans completed without static misses, but inspection
showed the fair runs were still in the bedroom; that evidence does not qualify
the fair or all activities. Inputs during animations can be discarded by the
original game. Preserve this distinction in release notes.

Native `--capture-dir` records periodic BMPs during a bounded headless run;
create the output directory first. `--trace-input` records injection times.
Review the captures and confirm the intended scene/activity before calling a
route covered. A black capture never qualifies visible gameplay.

Audio can be recorded to WAV with `--record-audio`. Buffer/sample counters and
nonzero PCM prove data flow; they do not prove correct pitch, timing, or human
listening quality. No physical audio output is used in automated tests.

## Import and setup

The importer was checked with the supported shaded ZIP (102 matching files)
and the owner's different EGA directory. The different edition was rejected
without changing the active imported executable. A pinned portable toolchain
build and self-contained Companion publish succeeded on the development host.
This is not a clean-machine Windows installer qualification.

## Publication boundary

Before publishing, inspect staged paths and run:

```powershell
python tools/pcrecomp/tools/audit_repo.py .
```

Never track original assets, generated translations, game executables, private
captures, or saved game data. Source metadata and hashes are distributable
project inputs; they do not grant a license to redistribute the original game.

## Development preview evidence (December 4, 2026)

- Fresh recursive clone of the public repository completed every setup step,
  imported verified files, built native C, packed the shared SDK, and published
  the self-contained Companion. Its native executable then completed a bounded
  title boot. Tool caches and the existing .NET SDK were available.
- The native fair entry was reviewed after the keyboard F route traversed the
  kitchen and living room. This qualifies that route’s visible destination,
  not every fair activity.
- Bounded C switch-table discovery raised the translated set to 12,329 blocks
  with zero lowering errors. The lifter now rejects unsupported lowering before
  producing a build rather than accepting a diagnostic stub.
- Three native regression suites and 96 compiled-block reference comparisons
  passed after the PIC mask/priority/EOI fixes.
- GitHub’s Windows installer build completed successfully. Running that installer
  through a new user installation remains separate qualification work.

The Git-free Companion package was extracted into a path containing spaces.
A copy of the actual adapter probe inside that package applied an original-file
source path, called `SetupAsync`, verified readiness, and launched the newly
built native executable headlessly. It passed with the original executable
unchanged. The package contains zero original files, generated game files, or
native game executables; its Companion and source are the bootstrap.

All 26 refreshed house scans completed without static misses. Four attempted
fair-letter scans also exited successfully, but their captures showed home
activities: the prelude F input arrived too early. They are explicitly excluded
from fair-activity qualification. The separate reviewed fair-entry route remains
the valid evidence for reaching that area.
