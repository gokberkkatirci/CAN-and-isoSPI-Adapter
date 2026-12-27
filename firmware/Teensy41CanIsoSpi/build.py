#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 gokberkkatirci
# SPDX-License-Identifier: MIT
"""Build with checked dependencies. Run from any directory; no upload occurs."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

CORE = "teensy:avr"
CORE_VERSION = "1.62.0"
LIBRARY_VERSION = "2.1.16"
INDEX = "https://www.pjrc.com/teensy/package_teensy_index.json"
FQBN = "teensy:avr:teensy41:usb=serial"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cli", default="arduino-cli")
    parser.add_argument("--config-file", type=Path)
    parser.add_argument("--install", action="store_true", help="Download pinned core and library")
    args = parser.parse_args()
    cli = [args.cli]
    if args.config_file:
        cli += ["--config-file", str(args.config_file.resolve())]
    if args.install:
        for command in [
            ["core", "update-index", "--additional-urls", INDEX],
            ["core", "install", f"{CORE}@{CORE_VERSION}", "--additional-urls", INDEX],
            ["lib", "install", f"ACAN2517FD@{LIBRARY_VERSION}"],
        ]:
            subprocess.run(cli + command, check=True)
    cores = json.loads(subprocess.check_output(cli + ["core", "list", "--json"], text=True))
    installed = {p["id"]: p.get("installed_version") for p in cores["platforms"]}
    if installed.get(CORE) != CORE_VERSION:
        raise SystemExit("Install the pinned Teensy core with --install")
    libraries = json.loads(subprocess.check_output(cli + ["lib", "list", "ACAN2517FD", "--json"], text=True))
    versions = [p["library"]["version"] for p in libraries.get("installed_libraries", [])
                if p["library"]["name"] == "ACAN2517FD"]
    if versions != [LIBRARY_VERSION]:
        raise SystemExit("Install the pinned ACAN2517FD library with --install")
    sketch = Path(__file__).resolve().parent
    repo = sketch.parents[1]
    output = repo / "firmware/build/teensy"
    output.mkdir(parents=True, exist_ok=True)
    # Verbose build logs/ELF files can contain local paths; build/ is ignored.
    subprocess.run(cli + ["compile", "--fqbn", FQBN, "--warnings", "all",
                          "--build-path", str(output / "cache"),
                          "--output-dir", str(output), str(sketch)], check=True)
    image = output / "Teensy41CanIsoSpi.ino.hex"
    source_files = [*sketch.glob("*.ino"), *sketch.glob("*.h"), Path(__file__).resolve()]
    manifest = {
        "firmware": "0.2.0", "protocol": 1, "hardware": "T41-R0D",
        "status": "Build verified; not tested on hardware",
        "fqbn": FQBN, "core": CORE_VERSION, "ACAN2517FD": LIBRARY_VERSION,
        "arduino_cli": subprocess.check_output(cli + ["version"], text=True).strip(),
        "source_sha256": {str(p.relative_to(repo)): hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in sorted(source_files)},
        "image_sha256": hashlib.sha256(image.read_bytes()).hexdigest(),
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print("Built HEX and source manifest in firmware/build/teensy (ignored by Git)")


if __name__ == "__main__":
    main()
