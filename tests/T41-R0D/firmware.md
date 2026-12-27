# Teensy 4.1 adapter firmware verification

Current version: **0.2.0** for T41-R0D, protocol 1.

| Check | Result |
|---|---|
| Host tests, 2026-12-27 | Pass |
| Real Teensy build of this version | Not done |
| Test on hardware | Not done, no Teensy adapter has been built yet |

## Host tests

[smoke.cpp](../../firmware/tests/teensy/smoke.cpp) compiles the complete sketch against stand-ins for the Teensy, FlexCAN_T4, SPI and ACAN2517FD interfaces and runs it with the address and undefined-behavior sanitizers. It covers command parsing and limits, receive queues, CAN start-up and faults, USB backpressure, isoSPI framing, chain scanning with PEC errors, and labels.

```sh
clang++ -std=c++17 -Wall -Wextra -Werror \
  -fsanitize=address,undefined -fno-omit-frame-pointer \
  -DARDUINO_TEENSY41 -I firmware/tests/teensy/fakes \
  firmware/tests/teensy/smoke.cpp -o teensy-smoke
./teensy-smoke
```

The stand-ins do not model electrical behavior, timing, interrupts or real USB transfers.

## Teensy build

An earlier 0.2.0 for T41-R0B passed a real build on 2026-11-20 with Arduino CLI 1.6.0, Teensy board package 1.62.0 and ACAN2517FD 2.1.16. Since then the `ISO_INTR` field of `STATUS` was removed for T41-R0D and the board name in `VERSION` was changed. The build has not been repeated after these edits. [build.py](../../firmware/Teensy41CanIsoSpi/build.py) repeats it with the same versions.

## Fixed in 0.2.0

- Channel numbers 7 to 9 were accepted, although the board has six channels. This could write outside the channel tables. Versions before 0.2.0 should not be used.

## Open

Upload through the carrier USB-C and pogo pins, CAN traffic on each port, isoSPI timing, chain scanning with real devices, and the USB-C power-budget reading.
