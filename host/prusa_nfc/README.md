# Phoenix OpenTag - Prusa NFC Reader

## Experimental checkpoint - 2026-12-12

Standalone communication with the original Prusa ANFC
NFC reader using USB-CAN FD and Cyphal.

## Tested environment

- Linux (Kubuntu)
- Python 3.14.4
- PyCyphal 1.27.1
- Original Prusa ANFC firmware
- SocketCAN USB adapter

Python dependencies are pinned in requirements.txt.

## Upstream DSDL source

Repository:
https://github.com/prusa3d/Prusa-Firmware-Buddy

Commit:
7d9a6f1e13e723d64ddd2cb475d33060731418a8

Commit date: 2026-11-26

DSDL namespaces:
- src/can/data_types/prusa3d
- src/can/data_types/public_regulated_data_types/uavcan
- src/can/data_types/public_regulated_data_types/reg

## Hardware and wiring

**Alternative validated on 2026-12-17:** [BIGTREETECH U2C V2.1 with Candlelight 2.5 and single-USB ANFC power](U2C_CAN_FD.md). This adapter uses CAN FD at 125000/125000 bit/s; the 126000 data bitrate below applies to the earlier SH-C31A test.

The tested setup uses the original Prusa FDM-M-NFC
board, a DSD TECH SH-C31A USB-CAN FD adapter and
a shared 5 V USB power supply.

See the [hardware guide](HARDWARE.md) for the bill of
materials, verified wiring, photographs, electrical
schematic and safety precautions.

**Warning: the original red wire is GND and the
blue wire is +5 V.**

## CAN configuration

    sudo ip link set dev can0 type can bitrate 125000 dbitrate 126000 fd on
    sudo ip link set can0 up

The 0.05% bitrate warning was observed in successful tests.

## Cyphal configuration

| Parameter | Value |
|---|---|
| Interface | can0 |
| Arbitration bitrate | 125000 |
| Data bitrate | 126000 |
| CAN FD MTU | 64 |
| Disable BRS | True |
| Host node ID | 1 |
| ANFC node ID | 2 |
| Request service | 101 |
| AcceptEvent service | 100 |
| Event subject | 1000 |

## DSDL generation

From the test workspace, with Prusa-Firmware-Buddy
and the Python virtual environment already present:

    .venv/bin/python -c "import pycyphal.dsdl; from pathlib import Path; p=Path('Prusa-Firmware-Buddy/src/can/data_types'); print(pycyphal.dsdl.compile_all([p/'prusa3d', p/'public_regulated_data_types/uavcan', p/'public_regulated_data_types/reg'], output_directory='generated', allow_unregulated_fixed_port_id=True))"

This generation procedure has not been rerun during
the repository migration.

## Reader initialization

1. disable_radio
2. Wait 2 seconds
3. set_config: auto_forget_tag = True
4. enable_radio
5. reset_state

The auto_forget_tag configuration enables automatic
detection of previously removed tags.

## Scripts

### prusa_nfc_scan.py

Continuous NFC scanning, tag detection, tag removal
and initial 64-byte RAW reading.

- R + Enter: reset reader
- Q + Enter: quit

### prusa_nfc_read_full.py

Complete RAW reading of an OpenPrintTag NDEF message.

Validated with 64-byte chunks.
Prusa RAW request buffer limit: 114 bytes.

### flash_anfc.py

Experimental firmware update utility.
Also provides shared imports and device constants.

Firmware loading is disabled when imported.
Executing the firmware update requires --flash.

The firmware binary is not distributed.
Firmware flashing is not required for normal reading
when the antenna already has working firmware.

## Running with the existing test environment

From this repository directory:

    PYTHONPATH="$HOME/Projects/prusa-nfc-test/generated" ~/Projects/prusa-nfc-test/.venv/bin/python prusa_nfc_scan.py

For complete reading:

    PYTHONPATH="$HOME/Projects/prusa-nfc-test/generated" ~/Projects/prusa-nfc-test/.venv/bin/python prusa_nfc_read_full.py

## Validated results

- Dynamic node ID allocation
- NFC radio initialization
- Automatic tag detection
- Tag removal detection
- Repeated detection of the same tag
- Detection of different tags
- Software reader reset
- Script restart without power cycling
- Complete OpenPrintTag NDEF reading

PolyTerra reference test:

- RAW data: 315 bytes
- NDEF message: 307 bytes
- MIME type: application/vnd.openprinttag

Historical filament consumption values may be inaccurate
because some physical tags have been reused.

## Current limitations

- Hardware UID is currently hardcoded.
- Generated DSDL modules are external dependencies.
- Continuous scanning and full reading are separate scripts.
- Automatic OpenPrintTag decoding is pending integration.
- Bambu Lab compatibility with this reader is not yet validated.
- Repository copies passed hardware scanning and full RAW reading tests on 2026-12-12.
- Startup with a tag already present requires further testing.

## Roadmap

- Unify continuous scanning and full RAW reading.
- Reuse the existing Phoenix OpenPrintTag decoder.
- Validate Bambu Lab compatibility.
- Measure practical reading distance.
- Perform long-term stability tests.
- Integrate with Phoenix OpenTag, Spoolman, Moonraker
  and OrcaSlicer.


## Second checkpoint - 2026-12-12

The original Phoenix C++ parser and JSON serializer
are now shared with the Prusa ANFC reader.

### New components

- tag_parser_bridge.cpp: C ABI wrapper.
- tag_decoder.py: Python ctypes interface.
- build_decoder.sh: reproducible native library build.
- prusa_nfc_reader.py: continuous automatic reader.

### Build

From this directory:

    bash build_decoder.sh

### Run

    PYTHONPATH="$HOME/Projects/prusa-nfc-test/generated" ~/Projects/prusa-nfc-test/.venv/bin/python prusa_nfc_reader.py

### Validated results

- All original C++ host tests passed.
- 40000 malformed-input cases passed.
- Python decoder and error handling tests passed.
- PolyTerra full reading and JSON decoding passed.
- PolyTerra removal and reinsertion passed.
- Spectrum spool replacement passed.
- Script restart with Spectrum tag already present passed.
- No manual reset or power cycling required.

### Regression fixture

tests/fixtures/prusa_polyterra.bin

315 bytes acquired from a real OpenPrintTag.

SHA256:
ade83774d64537f13ebcf0dfb07259e0d38e412c56ca93224f5640e03e10ee24

### Remaining limitations

- UID byte order requires cross-reader verification.
- Cold power-on with a tag present remains untested.
- Current reader supports the tested E1 NDEF layout.
- Automatic recovery after failed reads is pending.
- Bambu Lab support remains untested.
- Daemon integration is pending.
- Native library must be rebuilt on the target architecture.


## Third checkpoint - 2026-12-12

### Automated regression tests

Permanent Python regression tests are available in
`tests/test_prusa_tag_decoder.py`.

- 11 dedicated decoder tests passed.
- 143/143 project-wide Python tests passed.
- 100 consecutive decoding operations passed.
- Automatic native decoder compilation.
- No NFC hardware required for these tests.

Run from the repository root:

    python3 -m unittest discover -s tests -p 'test_prusa_tag_decoder.py' -v

### Experimental NFC reading range

A single OpenPrintTag was successfully read in three
different conditions:

- Tag directly against the antenna.
- Tag on the opposite side of the spool.
- Tag on the opposite side of the spool, with an
  additional air gap of approximately 40-50 mm.

All three tests returned the same UID and the complete
315-byte payload, followed by successful JSON decoding.

Estimated successful antenna-to-tag distance: 120 mm.
Conservative preliminary design target: 110 mm.

These are preliminary experimental results, not a
guaranteed reading range. Repeatability, different
spool materials and angular positions remain to be tested.


## Fourth checkpoint - 2026-12-13

### Experimental NFC-A firmware

The original Prusa ANFC board now successfully detects
passive MIFARE Classic 1K and NTAG215 tags using
experimental firmware.

OpenPrintTag NFC-V regression tests passed.

Bambu Lab detection and NFC-A range optimization
remain under investigation.

See the [experimental firmware documentation](experimental/README.md)
for source patches, host tools, validated results,
limitations and the complete technical investigation.

## Fifth checkpoint - 2026-12-17

The BIGTREETECH U2C V2.1 with Elmue Candlelight 2.5 was successfully tested with the existing standalone ANFC reader on Kubuntu. A single USB connection supplied power and data; the ANFC supply measured 5.17 V. Cyphal node allocation, radio initialization, complete 315-byte OpenPrintTag reading and JSON decoding all passed without changes to the reader software. See [the U2C guide](U2C_CAN_FD.md) for the verified firmware backup, flashing, wiring, SocketCAN configuration and remaining validation.
