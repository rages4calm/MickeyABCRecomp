# Validation

## Isolation

Routine runs use `SDL_VIDEODRIVER=dummy`, `SDL_AUDIODRIVER=dummy`, bounded
deadlines, scripted keyboard events, and below-normal process priority. They
never send physical input or play audible sound. Private captures and logs stay
under ignored `work/` and `.local/` directories.

Windows rendering and Companion page tests use `tools/hidden_run.py`. It creates
a separate invisible desktop and never calls SwitchDesktop. Renderer tests use
the Windows video driver only inside that desktop, dummy audio, and scratch
preferences. Other projects are read-only references.

## Regression and CPU checks

```powershell
$env:PATH=(Resolve-Path Game).Path+';'+$env:PATH
$env:SDL_VIDEODRIVER='dummy'
$env:SDL_AUDIODRIVER='dummy'
ctest --test-dir .local/player-build --output-on-failure
python tools/verify_blocks.py
```

Use CTest from the downloaded portable CMake toolchain if it is not on PATH.
Eight suites cover:

| Check | Evidence boundary |
|---|---|
| CPU arithmetic and flags | 217 checks from pcrecomp's runtime self-test |
| Sound Blaster | DSP reset, PCM sample order including the final sample, one-shot IRQ |
| PIC | Interrupt masks, fixed priority, in-service state, EOI |
| PIT | Fractional phase and coalesced pending edges |
| Memory bridge | Hook address range and 16-bit segment-offset wrapping |
| Expanded compositor | Added original pixels, native framebuffer identity, camera bounds, both floor origins, complete signs, stale-sign rejection, transparency, dirty clipping, read-only guest state |
| Fast transitions | Camera movement detection, stationary-frame pacing, scene reset, rounded half-duration waits |
| VGA | Register readback, four-plane latches, write/read modes, map masks, chain-4 addressing |

The compiled-block probe compares 96 deterministic native blocks with Unicorn
x86-16: registers, defined flags, memory, and control flow. It excludes I/O,
REP, undefined-flag cases, and stack-wrap cases Unicorn does not model correctly.
This is CPU conformance evidence, not a proof of every original instruction.

## All alphabet routes

```powershell
python tools/smoke_activities.py --area all --jobs 4 --widescreen --letter-case upper --output work/final2-upper
python tools/smoke_activities.py --area all --jobs 4 --widescreen --letter-case lower --output work/final2-lower
```

Use fresh output directories. The native harness waits at the original letter
input routine, records injection and actual BIOS consumption, and waits until
the original game returns to its input loop. House runs wake Mickey first;
fair runs wake him and complete the F travel route before the target letter.
Each route checks a reviewed 320-pixel scene band by SHA-256 to confirm its
intended area, even inside the expanded framebuffer. With widescreen requested,
the area prelude must also be at least 392 pixels wide (392x184 indoors, 426x200 outdoors).

The release checks cover 26 house and 26 fair letters in each case mode:
104 acknowledged and completed routes, verified destinations, and no missing
static targets. Reports are `work/final2-upper/report.json` and
`work/final2-lower/report.json`. A return to the input loop qualifies route
completion; it does not certify every animation frame or educational interaction.

Earlier fixed-delay scans could discard keys during animations and accidentally
remain in the bedroom. They are superseded and do not qualify fair coverage.

## Readability, colors and rendering

The visual reference is the owner's shaded-artwork gameplay video:
https://www.youtube.com/watch?v=b_kUSpgKZn0 . Native title, house, fair, and word
banners are compared with that reference, separately from route success.

The readability report exposed an actual VGA bridge defect: indexed register
reads returned open-bus values, and 256-color memory accesses bypassed the latch
pipeline. Correct register readback and VGA read/write semantics restore the
word banners and scrolling sprites. The RADIO sequence was reviewed before and
after the fix against video seconds 54–64; QUILT, ZIPPER and X-RAY are checked
as additional examples. Final captures are reviewed at display size, not only
as small contact-sheet thumbnails. Black images never qualify visible play.

Presentation targets 60 Hz; this does not invent new original animation frames.
Expanded mode composes 426x200 outdoors and 392x184 indoors from the original
320-pixel framebuffer plus resident original side artwork. Indoor framing
removes the 16-row neighboring-floor strip and narrows the extra sides in the
same proportion, preserving all 320 original columns, the letter banners and
character proportions within 16:9. The compositor regression checks that rows
outside the active floor never reach its world output. Downstairs cropping
follows the visible background's origin; native word-sign pixels stay at the
top of the presentation. The final presentation-only changes are checked
separately on W/D/U and W/A/C, including a lowercase APPLE route, after the
complete 104-route sweep.
Titles and case selection remain 4:3. Wider windows preserve those
aspects. Integer square-pixel scaling is optional.

Private high-resolution waits avoid changing a system-wide timer setting.
Faster scrolling transitions halve the original frame-wait threshold only
after an observed camera movement. Stationary frames, original timestamps,
PIT/DSP clocks and music/voice rates remain unchanged. An original/fast W/R
comparison at 1x completed in 24.580/23.659 seconds with 2,800 bitmap calls and
148,992 PCM samples in both runs. This measures that route, not a fixed whole-
game speedup. The earlier frozen-clock prototype had no effect on this route
and was replaced before the release package was published. The separate game-speed setting also changes music timing; voices
retain their original sample rate. Native frame and bitmap timings are logged;
GPU/display smoothness on the owner's physical screen is not qualified.

## Companion, import and package

```powershell
dotnet run --project tests/CompanionProbe -- .local/companion-probe-fresh
python tools/hidden_run.py --output .local/ui-probe-fresh --timeout 25 -- Companion/mickey-abc.Companion.exe --smoke-test .local/ui-probe-fresh/pages
```

The actual adapter probe persists settings, checks readiness, obtains the real
launch plan and boots the native title with dummy drivers and a three-second
limit. It verifies that the imported executable hash is unchanged. A separate
probe renders all six Companion pages on an invisible desktop.

The importer verifies 102 supported files. The different 16-color edition is
rejected before changing the active import. Release ZIP validation extracts to
a fresh path containing spaces and uses the actual Companion adapter to import,
build and launch locally without a Git checkout. Cached verified tool downloads
are available on this development host; this is not clean-machine validation.

The community `recomplauncher.json` validates against the upstream SDK schema.
The separate sp00nznet installer is built through its pinned upstream workflow.
An actual community client installation and either public catalog listing are
not claimed.

## Audio scope

`--record-audio file.wav` captures native FM/PCM data without physical output.
Nonzero samples and buffer/IRQ counters prove data flow, not human listening
quality, speaker balance, or exhaustive pitch/timing fidelity. Human listening
and a full manual playthrough remain release limitations.

## Publication boundary

Inspect staged paths and run before publishing:

```powershell
python tools/pcrecomp/tools/audit_repo.py .
```

Never track original assets, generated translations, native game executables,
private captures, or saved data. The package builder checks paths and original
file hashes, and records the committed source identity and ZIP SHA-256. The
public preview contains owned source, pinned dependency source, and Companion;
players import original files and build their native game locally.
