# Mickey’s ABC’s Companion

Uses the shared Companion Launcher SDK 0.3.0. `GameAdapter.cs` supplies asset

verification, setup, settings, and the native launch plan. Gameplay uses the

keyboard. The adapter exposes only settings implemented by the native runtime.

Run `Setup.cmd` from the project root to pack the pinned SDK, build the native

game, and publish a self-contained Windows Companion under `Companion/`.

Open `Play.cmd` afterward. Development build: `dotnet build -c Release` here,

using .NET SDK 10 or newer after the local packages have been packed.

`MICKEY_COMPANION_DATA` selects scratch preferences for tests. Automated page

captures run through `tools/hidden_run.py` on a separate invisible desktop;

never start the page probe directly on the owner’s desktop. See root

`VALIDATION.md` for the actual adapter-to-engine headless probe.

Settings live in the shared SDK’s local application-data directory. Original

game files live under `game_data/vga`, separately from Companion preferences.

Both remain local. No original game assets or generated game code are included.
