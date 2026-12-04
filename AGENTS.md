# Mickey's ABC's native recompilation

Preserve the shaded artwork and colors shown in the owner's reference video:
https://www.youtube.com/watch?v=b_kUSpgKZn0 . Hardware edition names are secondary
to that visual target. No startup code-selection puzzle.

## Testing without interrupting the owner

- Do not open windows on the owner's desktop or use desktop automation without
  telling the owner first. Routine testing must not take focus, move the pointer,
  type into other apps, play audible sound, or touch physical controllers.
- Follow Illusion of Gaia's approach: bounded scripted native runs with
  `SDL_VIDEODRIVER=dummy` and `SDL_AUDIODRIVER=dummy`, screenshots and receipts.
- Real Windows Forms tests run only through `tools/hidden_run.py` on a separate
  invisible Windows desktop. Never call SwitchDesktop. Use scratch preferences.
- Do not qualify a black capture as visible gameplay. Separate CPU conformance,
  executed-route coverage, reviewed pictures, audio data flow, and human listening.
- Keep game files, generated C, game binaries and private test evidence ignored.
  Inspect staged paths and run the pcrecomp repository audit before publishing.
- Other projects are read-only references. Do not modify their sources, settings,
  saves, installations, or running applications.
- The owner has authorized the GitHub project, Companion launcher integration,
  recomp-launcher support, and clear instructions for importing original files.
