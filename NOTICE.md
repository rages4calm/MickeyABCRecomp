# Third-party notices

The project source is MIT licensed. The screenshots in docs/screenshots/ show
the original game artwork and retain its original copyright. Original game code,
artwork, music, voices and other game content are outside the project’s MIT license.
Players supply the original game files for import and local recompilation.

- [pcrecomp](https://github.com/sp00nznet/pcrecomp), MIT, copyright 2026 sp00nz.
  The static lifter uses its decoder and arithmetic lowering; the CPU helpers and
  DOS/video/input/timer compatibility sources originate in its recomp16 runtime.
- [Bolo recomp](https://github.com/sp00nznet/bolo), MIT, copyright 2026
  Ned Heller / sp00nznet. The compatibility layer and EGA plane model in
  `src/recomp/` were adapted from Bolo, which also credits the Civ recomp runtime.
  Original source comments are retained.
- [Companion launcher](https://github.com/rages4calm/companion-launcher), MIT,
  copyright 2026 Carl Prewitt Jr. Used through pinned source and local packages.
- [ymfm](https://github.com/aaronsgiles/ymfm), BSD 3-Clause, copyright
  2021 Aaron Giles. YM3812 FM synthesis is compiled from pcrecomp's vendored copy.
- [SDL2](https://libsdl.org/), zlib license. Downloaded by setup; see the
  license accompanying the SDL2 development distribution.
- [blast](https://github.com/madler/zlib/tree/master/contrib/blast), zlib-style
  license, copyright 2003, 2012, 2013 Mark Adler. `tools/dcl.py` is an altered
  Python port of its PKWARE DCL decoder, used to unpack the player's DOS disks.
  The complete license notice is retained in that source file.
- The installer uses [recomp-launcher](https://github.com/sp00nznet/recomp-launcher),
  MIT, through its pinned reusable build workflow.

Full licenses for the copied or pinned source dependencies are in `licenses/`
and the respective submodules. This is an independent fan project, unaffiliated
with Disney and the original game developers or publishers.
