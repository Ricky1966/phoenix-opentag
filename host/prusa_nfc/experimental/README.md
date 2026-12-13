# Prusa ANFC - Experimental NFC-A Support

Checkpoint: 2026-12-13

## Objective

Extend the original Prusa ANFC reader with NFC-A
support while preserving its existing NFC-V and
OpenPrintTag functionality.

The long-term objective is a standalone, multi-format
filament identification system for Phoenix OpenTag,
Spoolman, Moonraker and OrcaSlicer.

## Experimental results

| Function | Status |
|---|---|
| Standalone USB-CAN FD operation | Validated |
| Original firmware recovery | Validated |
| Experimental firmware flashing | Validated |
| Interactive NFC-A detection | Validated |
| Samsung S22+ card emulation | ATQA 04 00 |
| Passive MIFARE Classic 1K | ATQA 04 00 |
| Passive NTAG215 | ATQA 44 00 |
| OpenPrintTag NFC-V regression | Passed |
| Bambu Lab tag detection | Not yet successful |
| NFC-A anticollision and UID acquisition | Pending |
| MIFARE Classic memory reading | Pending |

## Current findings

The original Prusa ANFC hardware can detect passive
ISO14443-A tags using experimental firmware.

Two passive reference tags, approximately 30 mm in
external diameter, were successfully detected near
the outer edge of the Prusa antenna.

The Bambu Lab tag was independently identified as
MIFARE Classic 1K using a smartphone, but has not
yet produced a valid ATQA response on the ANFC.

Antenna coupling and RF sensitivity are currently
under investigation.

No hardware modifications were required.

## Hardware

- Original Prusa FDM-M-NFC ANFC board.
- ST25R3919B NFC frontend.
- STM32C092KCUX microcontroller.
- DSD TECH SH-C31A USB-CAN FD adapter.

See the [hardware guide](../HARDWARE.md).

## Upstream firmware

Repository:
https://github.com/prusa3d/Prusa-Firmware-Buddy

Required upstream commit:
7d9a6f1e13e723d64ddd2cb475d33060731418a8

Available source patches:

- [V3](firmware_patches/anfc-nfca-v3.patch)
- [V4](firmware_patches/anfc-nfca-v4.patch)

Each patch is relative to the upstream commit.
Apply only one patch to a clean upstream checkout.

Example from the upstream checkout:

    git apply --check /path/to/anfc-nfca-v4.patch
    git apply /path/to/anfc-nfca-v4.patch

V4 build command:

    python3 utils/build.py --preset coreone-anfc --build-type release --bootloader yes --skip-bootstrap --no-store-output --build-dir build-nfca-v4 -D HAS_CYPHAL_LOGGING:BOOL=ON

The build environment must already be initialized.

## V4 firmware footprint

| Resource | Used | Available |
|---|---:|---:|
| RAM | 28808 | 30720 |
| Flash | 90524 | 212864 |

Runtime stack high-water measurements remain pending.

## Host tools

The tools directory contains experimental utilities
for firmware recovery, updates, bootloader probing
and interactive NFC-A diagnostics.

The tools retain the original test workspace layout.
Use a separate workspace rather than overwriting
an existing working installation.

Python dependencies and generated Cyphal DSDL modules
are described in the [parent README](../README.md).

Public script copies require ANFC_UID to be set to
the independently verified 32-character hardware UID.

The public copies have passed syntax validation.
Hardware validation was performed with their original
local counterparts.

Firmware update tools retain strict image fingerprint
and SHA256 checks against the tested firmware builds.

Locally rebuilt binaries may differ and are not
automatically accepted by these tools.

## Firmware safety

Firmware binaries are deliberately not distributed.

Experimental firmware updates may render hardware
unusable. Review the recovery procedure before
attempting any update.

Original firmware recovery has been demonstrated
on the test hardware, but recovery from an arbitrary
corrupted application has not been demonstrated.

## Technical investigation record

The complete chronological development record,
including unsuccessful experiments, is available here:

[ANFC NFC-A investigation](ANFC_NFCA_INVESTIGATION.md)

## Licensing

The modified Prusa firmware source patches are
distributed under GNU GPL v3.0.

See the [original upstream license](firmware_patches/LICENSE-Prusa.md).

Phoenix OpenTag retains its existing AGPL v3 license.

This is an independent experimental project and is
not an official Prusa Research firmware release.

## Next steps

- Optimize passive NFC-A detection sensitivity.
- Investigate antenna coupling and receiver settings.
- Validate reliable Bambu Lab tag detection.
- Implement anticollision and UID acquisition.
- Implement MIFARE Classic memory reading.
- Preserve existing OpenPrintTag functionality.
