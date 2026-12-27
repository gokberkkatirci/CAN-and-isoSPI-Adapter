# Publication notes

The repository contains editable KiCad source for both adapters, the generator script for the Teensy 4.1 board, original visual models, two Arduino-style sketches with build instructions, and clearly labeled prototype manufacturing exports. Source references and model provenance are recorded in [third-party materials](../THIRD_PARTY.md).

Before each public push, check tracked files and history for credentials, local workspace paths, local KiCad settings (`*.kicad_prl` is ignored) and downloaded supplier CAD (`hardware/kicad/models/vendor/` is ignored). Generated routing intermediates under `hardware/teensy41/build/` and compiled firmware are ignored as well.

Since 2026-12-27 the hardware is licensed under the [CERN-OHL-P v2](../LICENSE) and the firmware under the [MIT License](../firmware/LICENSE); the [README](../README.md#license) shows which license covers which files. `LICENSE` is CERN's unmodified text and must stay that way.

CERN's [guide](https://gitlab.com/ohwr/project/cernohl/-/wikis/Documents/CERN-OHL-version-2) also recommends the text "Licensed under CERN-OHL-P v2" on the silkscreen. The current boards do not have it, because it would change the checked Gerber files. Add it with the next revision that changes the silkscreen.
