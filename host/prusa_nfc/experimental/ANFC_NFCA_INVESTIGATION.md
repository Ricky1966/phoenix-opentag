# Public technical investigation record

Device identifiers have been redacted.

# Phoenix OpenTag — Prusa ANFC NFC-A Investigation

Last updated: 2026-12-13
Checkpoint: STEP 39
Status: Experimental firmware compiled, not flashed.

## 1. Objectives

- Extend the original Prusa ANFC reader with NFC-A support.
- Preserve existing NFC-V / ISO15693 OpenPrintTag support.
- Detect Bambu Lab NFC-A tags.
- First milestone: REQA transmission and ATQA reception.
- Later milestones: anticollision, UID, authentication and decoding.
- Establish a reliable firmware recovery procedure before flashing.

## 2. Hardware

- Prusa ANFC FDM-M-NFC board.
- MCU: STM32C092KCUX.
- NFC transceiver: ST25R3919B.
- USB-CAN FD: DSD TECH SH-C31A.
- Linux driver: gs_usb.
- External 5 V antenna power supply.
- OpenPrintTag reading already demonstrated.
- Observed maximum reading distance: approximately 120 mm.
- Conservative design distance: 110 mm.

## 3. Development environment

Working directory:
~/Projects/prusa-nfc-test

Firmware repository:
~/Projects/prusa-nfc-test/Prusa-Firmware-Buddy

Firmware reference commit:
7d9a6f1e13e723d64ddd2cb475d33060731418a8

Experimental branch:
experiment/anfc-nfca

ST reference implementation:
~/Projects/prusa-nfc-test/ST25R3916-reference

Python environment:
- Python 3.14.4
- pycyphal 1.27.1
- python-can 4.6.1
- nunavut 2.3.1
- pydsdl 1.25.0

Virtual environment: .venv
Generated DSDL directory: generated

## 4. Original firmware backup

Files:
- fw-anfc.bin
- anfc-baseline/firmware
- anfc-baseline/firmware.bin
- anfc-baseline/firmware.map

Both original BIN copies have identical SHA-256:

1f00fff1608d28ec1835e871a7d692721fc2a16ce0f39ae3b7b424568e748ab1

BIN size: 212992 bytes.

Backup integrity verified.
Installed firmware identity has not been independently
verified by flash readback.

## 5. Experimental firmware changes

Modified files:

- src/module/nfc/nfc_st25r39xxb/ST25R39XXB.cpp
- include/st25r39xxb/ST25R39XXB.hpp
- src/puppy/anfc/src/cyphal_anfc_node.hpp
- src/puppy/anfc/src/cyphal_anfc_node.cpp
- src/puppy/anfc/src/main.cpp

New functions:

- prepare_nfca()
- nfca_detect()
- restore_nfcv_after_nfca()
- diagnostic_node_ready()
- run_nfca_diagnostic()

Implementation includes:

- NFC-V register snapshot.
- Temporary NFC-A configuration.
- REQA transmission.
- TX_END, RX_START and RX_END IRQ monitoring.
- Two-byte ATQA reception.
- FIFO validation.
- Restoration of NFC-V configuration.
- RAII-based cleanup.
- Reader reinitialization fallback.
- Cyphal diagnostic logging.

No full RFAL library imported.

## 6. NFC-A register configuration

Experimental configuration:

MODE: 0x08
BIT_RATE: 0x00
ISO14443A: 0x00
AUX: mask 0x84, value 0x80
RX_CONF1: 0x08
RX_CONF2: 0xED
RX_CONF3: 0x00
RX_CONF4: 0x00
MRT: 0x04
TIMER_EMV: mask 0x0F, value 0x00
TX_DRIVER: mask 0xF0, value 0xF0
CORR_CONF1: 0x51
CORR_CONF2: 0x00
AWS2: mask 0x3F, value 0x18

REQA diagnostic:
- NRT: 0x0052
- TX2: 0x00
- IRQ wait timeout: 10 ms per stage.
- Expected FIFO length: 2 bytes.

Snapshot includes 11 register-space-A registers,
3 register-space-B registers and IRQ configuration.

These settings are experimental.
ST25R3919B compatibility and RF behavior remain
to be validated before hardware testing.

## 7. Diagnostic startup sequence

- Initialize NFC readers.
- Wait up to three seconds for Cyphal node readiness.
- Skip diagnostic if readiness is not established.
- Select configured antenna or antennas.
- Save NFC-V configuration.
- Prepare NFC-A.
- Enable RF field.
- Transmit REQA.
- Attempt ATQA reception.
- Disable RF field.
- Restore NFC-V configuration.
- Report diagnostic result.
- Continue normal NFC task.

The readiness flag indicates that application_tick
has been reached after PnP allocation. It does not
guarantee continuous CAN connectivity.

## 8. Firmware builds

Normal build command:

python3 utils/build.py --preset coreone-anfc --build-type release --bootloader yes --skip-bootstrap --no-store-output

Diagnostic build command:

python3 utils/build.py --preset coreone-anfc --build-type release --bootloader yes --skip-bootstrap --no-store-output --build-dir build-nfca-logging -D HAS_CYPHAL_LOGGING:BOOL=ON

Keep normal and diagnostic build directories separate.

Original firmware memory usage:
- RAM: 27528 / 30720 bytes.
- Flash: 80432 / 212864 bytes.

Logging-only build:
- RAM: 28808 bytes.
- Flash: 88948 bytes.

Final experimental diagnostic build:
- RAM: 28824 / 30720 bytes (93.83%).
- Remaining static RAM: 1896 bytes.
- Flash: 90156 / 212864 bytes (42.35%).
- Firmware descriptor: 128 bytes.

Runtime stack high-water marks not measured.

Do not reduce task stack sizes or CAN heap merely
to accommodate experimental code.

Normal build BIN SHA-256:
511f7729675f85732f41732b7816cd42242222147b96de08e74fb0448ea8cda6

Experimental build BIN SHA-256:
4a1369b9fcba7a65787d1e7f02f8fa20e92dcce8f365cfc4b332619eab8c5912

Experimental firmware fingerprint:
a716d16d79162d23a630725ddac00582c261f1a540e5da06580fa882bc8c4673

Experimental build completed successfully.
Experimental firmware has not been flashed.

## 9. Cyphal communication

Host Node ID: 1
ANFC assigned Node ID: 2

ANFC UID:
<ANFC_UID>

Application node name:
cz.prusa3d.honeybee.nfc

CAN nominal bitrate: 125000.
Requested data bitrate: 126000.
Effective data bitrate: 125925.
CAN FD enabled.
BRS disabled in Python transport.

PnP allocation:
uavcan.pnp.NodeIDAllocationData.2

NFC request service: 101
NFC event acknowledgement service: 100
NFC event subject: 1000

Diagnostic logging:
uavcan.diagnostic.Record.1.1

## 10. Firmware update and recovery investigation

Original flashing script:
~/Projects/prusa-nfc-test/flash_anfc.py

Script characteristics:
- Verifies original BIN size.
- Verifies original BIN SHA-256.
- Verifies remote UID and application name.
- Requires GetInfo response.
- Uses ExecuteCommand 65533.
- Serves uavcan.file.Read requests.
- Transfers firmware in 256-byte chunks.
- Detects end-of-file request.
- Does not implement PnP allocation.
- Does not verify installed image after transfer.
- Does not establish independent recovery.

Keep original flashing script unchanged.

Relevant Prusa source files:

src/puppy/honeybee_shared/cyphal_node.hpp
src/puppy/honeybee_shared/cyphal_node.cpp
src/puppy/xbuddy_extension/cyphal_application_impl.hpp
src/puppy/xbuddy_extension/cyphal_types.hpp
doc/core-one-l/electronics.md
tests/unit/puppy/xbuddy_extension/cyphal_application_tests.cpp
utils/cyphal_dump.py

Findings:

The application ExecuteCommand handler does not
explicitly implement BEGIN_SOFTWARE_UPDATE.
The default virtual handler returns BAD_COMMAND.

The xBuddy Extension update manager identifies
Kocherga as the Cyphal bootloader.

Official upstream:
https://github.com/Zubax/kocherga

Prusa update logic:
- Application initialization/operational: restart.
- Bootloader BootDelay: wait.
- Bootloader BootCancelled: request software update.
- Bootloader NoAppToBoot: request software update.
- Bootloader AppUpdateInProgress: serve file.Read.

Kocherga heartbeat states:

Mode 3, Health 0, VSSC 0:
BootDelay.

Mode 3, Health 0, VSSC greater than 0:
AppUpdateInProgress.

Mode 3, Health 1:
BootCancelled.

Mode 3, Health 3:
NoAppToBoot.

Software update command: 65533.

Upstream Kocherga supports recovery from invalid
application images. Recovery after a dysfunctional
application may depend on watchdog integration.

Actual ANFC recovery behavior is not yet demonstrated.

## 11. CAN capture during antenna power cycle

STEP 36:

First observed candidate bootloader PnP frame:

197FE522##6FFFF<ANFC_UID>00E0

First subsequent application PnP frame:

197FE50E##60200<ANFC_UID>00E0

Observed timestamps:

1797158378.219449
1797158378.457512

Difference: 238.063 ms.

Both frames contain the expected ANFC UID.

Interpretation:
- First request contains node ID 65535.
- Subsequent requests contain node ID 2.
- First frame is a bootloader PnP candidate.
- Subsequent frames match application PnP behavior.

The measured interval is not a verified bootloader
timeout or full bootloader execution duration.

## 12. Bootloader diagnostic script

File:
~/Projects/prusa-nfc-test/probe_anfc_bootloader.py

Functions:
- Allocate Node ID 2 to the matching ANFC UID.
- Monitor anonymous PnP requests.
- Monitor Heartbeat messages from Node ID 2.
- Print monotonic timestamps, uptime, health,
  mode and vendor-specific status code.

No firmware update or restart commands.
No firmware transfer.

Execution:

cd ~/Projects/prusa-nfc-test
PYTHONPATH="$PWD/generated" .venv/bin/python probe_anfc_bootloader.py

STEP 39 results:

0.068s | PnP: Node ID richiesto=2
0.069s | Assegnazione Node ID 2: True
0.073s | HEARTBEAT node=2 uptime=142 health=0 mode=1 vssc=0

Last reported heartbeat:

25.112s | HEARTBEAT node=2 uptime=167 health=0 mode=1 vssc=0

Verified:
- PnP allocator works with application.
- Application heartbeat reception works.
- Health nominal.
- Application initialization mode.

Not verified:
- Bootloader heartbeat.
- Bootloader PnP allocation.
- Bootloader GetInfo.
- Independent firmware recovery.

No antenna restart was observed in this capture.
Repeat while power-cycling the antenna.

## 13. Automatic USB-CAN activation

Manual script:
~/Projects/prusa-nfc-test/can-up.sh

Systemd service:
/etc/systemd/system/phoenix-can@.service

Udev rule:
/etc/udev/rules.d/99-phoenix-can.rules

USB identification:
- Manufacturer: DSD TECH
- Product: SH-C31x
- Vendor ID: 1d50
- Product ID: 606f
- Serial: <USB_CAN_SERIAL>

Service commands:

ip link set dev INTERFACE down
ip link set dev INTERFACE type can bitrate 125000 dbitrate 126000 fd on
ip link set dev INTERFACE up

Udev matches the specific dongle serial number
and starts the systemd service automatically.

Hotplug test: PASSED.
Interface index changed from 12 to 13.
Systemd status: active (exited).
All ExecStart commands completed successfully.
CAN state: ERROR-ACTIVE.
Effective data bitrate: 125925.
Reported timing error: 0.05%.

Cold boot test: pending next PC restart.

Do not restart CAN configuration during firmware
transfer or active NFC operations.

## 14. Outstanding tasks

- Repeat bootloader diagnostic with antenna power cycle.
- Confirm bootloader PnP allocation and heartbeat.
- Establish bootloader identification procedure.
- Establish independent firmware recovery procedure.
- Verify update image format and descriptor.
- Verify firmware after transfer.
- Validate ST25R3919B NFC-A register settings.
- Verify RF field management and restoration.
- Evaluate runtime stack usage and watchdog behavior.
- Perform first experimental firmware flash only
  after recovery procedure is adequately validated.
- Test REQA and ATQA with Bambu Lab tags.
- Perform OpenPrintTag regression testing.

## 15. Development rules

- One operation at a time.
- Verify every modification.
- Preserve original firmware and backup.
- Record successful and unsuccessful experiments.
- Separate verified facts from hypotheses.
- No experimental firmware publication.
- No commit or push without authorization.
- No flash until recovery is validated.
- Update this investigation log at every checkpoint.


## 16. STEP 42 - Active bootloader power-cycle test

Date: 2026-12-13

Application heartbeat before power cycle:
2.289s | uptime=289 health=0 mode=1 vssc=0

During antenna power-off:
- CAN RX/TX Warning State.
- CAN RX/TX Passive State.
- Host heartbeat transmission timeouts.
- PyCyphal SocketCAN thread failure.
- _socketcan.py line 324.
- AssertionError: Unreachable.

After antenna power-on:

27.330s | PnP requested Node ID=65535
27.331s | Node ID 2 assignment: True
27.331s | PnP requested Node ID=2
27.331s | Node ID 2 assignment: True
27.340s | uptime=1 health=0 mode=1 vssc=0

Last heartbeat:
50.368s | uptime=24 health=0 mode=1 vssc=0

Verified:
- Antenna power cycle occurred.
- Candidate bootloader PnP request captured.
- Allocation response submitted by host.
- Original application restarted.
- Application communication resumed.

Not verified:
- Bootloader acceptance of Node ID allocation.
- Bootloader heartbeat in software update mode.
- Bootloader GetInfo response.
- Independent firmware recovery.

Suspected issue:
Host transmissions while the antenna is unpowered
may cause missing CAN acknowledgements and error
counter escalation.

The PyCyphal SocketCAN assertion requires investigation.
Observed timestamps may include receive queue delays.

Next approach:
Investigate a controlled software restart instead
of physically interrupting the antenna power supply.
Avoid transmitting firmware update commands.

No firmware flashed.

## 17. STEPS 44-46 - Successful Kocherga access

Date: 2026-12-13

Source inspected:
src/puppy/honeybee_shared/cyphal_node.cpp
Lines 73-81.

The application restart handler calls
NVIC_SystemReset() immediately.
No ExecuteCommand response is expected.

New diagnostic script:
probe_anfc_restart.py

The script verifies the ANFC UID and application
name before sending ExecuteCommand RESTART (65535).
PnP allocation and heartbeat monitoring remain active.

Observed results:

2.012s | DEVICE VERIFIED
2.012s | SENDING SOFTWARE RESTART
2.787s | PnP requested Node ID=65535
2.787s | Node ID 2 assignment: True
3.014s | Restart response: None
3.022s | uptime=1 health=1 mode=3 vssc=0
16.025s | uptime=14 health=1 mode=3 vssc=0

RESULT: SUCCESS.

Kocherga bootloader access confirmed on actual ANFC
hardware.

Heartbeat interpretation:
- Mode 3: SOFTWARE_UPDATE.
- Health 1: ADVISORY.
- VSSC 0.
- Kocherga state: BootCancelled.

Verified:
- Controlled software restart.
- Bootloader PnP allocation.
- Bootloader heartbeat reception.
- Stable bootloader communication.
- No CAN errors reported during test.
- No physical power interruption required.

Bootloader remained active throughout observation.

Outstanding:
- Verify bootloader GetInfo.
- Verify non-destructive return to application.
- Validate recovery without a working application.
- Validate firmware image format.
- Implement and validate firmware transfer procedure.
- Verify installed firmware integrity after transfer.

No firmware flashed.
No commit or push.

## 18. STEP 48 - Bootloader GetInfo verification

Date: 2026-12-13

RESULT: SUCCESS.

Direct GetInfo request to Node ID 2 succeeded
while the antenna was in Kocherga BootCancelled state.

Protocol version: 1.0
Hardware version: 51.17
Software version: 0.0
Software VCS revision ID: 0
UID: <ANFC_UID>
Name: cz.prusa3d.honeybee.nfc
Software image CRC: 6866268016880003413
Certificate of authenticity: empty

UID matches original ANFC hardware.
Node name matches the application name.

Bootloader communication remains available after
the diagnostic restart script has been stopped.

The reported software image CRC may provide
a method to verify the installed application image.

Outstanding:
- Verify CRC algorithm and image descriptor.
- Compare installed image CRC with original backup.
- Verify non-destructive return to application.
- Validate independent firmware recovery.

No firmware flashed.

## 19. STEPS 50-53 - Firmware descriptor verification

Date: 2026-12-13

RESULT: SUCCESS.

Relevant source:
utils/gen_puppies_descriptor.py

Prusa firmware descriptor:
- Located in the final 128 bytes of the BIN.
- Absolute offset: 0x33F80.
- Firmware type: 12321 (0x3021).
- Dump offset: 4 bytes.
- SHA256 fingerprint: 32 bytes.
- Fingerprint offset: 0x33F88.
- Dump size: 4 bytes.

Fingerprint algorithm:
SHA256(binary_data[:-128])

No salt is used by this descriptor generator.

Standard Kocherga magic and APDesc00 signature
were not found in the four inspected BIN files.

Original firmware fingerprint:
5529c2de61e2495f24170fa770d94efbdd5abffa92d78aae0c3e7cc81528e277

Normal build fingerprint:
9fc0fbaac68ac47021ad1a546dc0c2fb04b7abdecf044a96e15aae08cbe42129

Experimental NFC-A build fingerprint:
a716d16d79162d23a630725ddac00582c261f1a540e5da06580fa882bc8c4673

All four BIN files passed:
- Firmware type validation.
- Independent SHA256 fingerprint calculation.
- Stored versus computed fingerprint comparison.

GetInfo software_image_crc values:

Original:     0x5F49E261DEC22955
Normal build: 0x70C48AC6AAFBC09F
Experimental: 0x232D16796DD116A7

The original firmware fingerprint prefix matches
the value reported by the actual ANFC bootloader.

For the inspected original firmware, the reported
value corresponds to the first eight SHA256 bytes
interpreted as a little-endian unsigned integer.

Expected values for the other builds were calculated
offline and have not yet been verified on hardware.

This provides a firmware identification mechanism,
but is not equivalent to a complete flash readback.

No firmware flashed.

## 20. STEP 55 - Non-destructive return to application

Date: 2026-12-13

RESULT: SUCCESS.

Procedure:
- Stop active diagnostic software.
- Disconnect antenna power.
- Wait five seconds.
- Restore antenna power.
- Wait five seconds.
- Start probe_anfc_bootloader.py.

Observed:
0.420s | PnP requested Node ID=2
0.421s | Node ID 2 assignment: True
0.428s | uptime=7 health=0 mode=1 vssc=0
12.443s | uptime=19 health=0 mode=1 vssc=0

Verified:
- Non-destructive exit from Kocherga.
- Original application startup.
- Successful PnP allocation.
- Stable application heartbeat.
- No CAN errors reported.

Both transitions are now demonstrated:
Application -> Bootloader: ExecuteCommand RESTART.
Bootloader -> Application: physical power cycle.

Functional NFC reading regression test still pending.
Independent recovery from a broken application
and actual firmware restoration remain unverified.

No firmware flashed.
No commit or push.

## 21. STEP 57 - OpenPrintTag regression test

Date: 2026-12-13

RESULT: SUCCESS.

Reader:
Phoenix-OpenTag/host/prusa_nfc/prusa_nfc_reader.py

Tag UID: E004010866073472
Bytes read: 315
Brand: Spectrum Fillament
Material: The Filament PLA
Diameter: 1.75 mm
Density: 1.24023438
Nominal net weight: 1000 g
Empty container weight: 180 g
Minimum nozzle temperature: 210 C
Minimum bed temperature: 50 C
Color: #000000FF

Verified:
- Reader initialization.
- Tag detection.
- Complete NFC-V data acquisition.
- OpenPrintTag JSON decoding.
- Tag removal detection.
- Clean reader termination.

Original NFC-V functionality preserved after
Kocherga bootloader investigation.

No CAN errors reported.
No firmware flashed.
No commit or push.

## 22. STEPS 59-66 - Full firmware salted SHA256 verification

Date: 2026-12-13

RESULT: SUCCESS.

Relevant Prusa source files:

src/puppy/xbuddy_extension/cyphal_application_impl.hpp
src/puppy/xbuddy_extension/cyphal_types.hpp
src/puppy/honeybee_shared/cyphal_node.hpp
src/puppy/honeybee_shared/salted_app_hash_command_server.cpp
src/puppy/honeybee_shared/salted_app_hash_command_server.hpp
src/puppy/honeybee_shared/self_hash.cpp
src/puppy/honeybee_shared/self_hash.hpp

Prusa ExecuteCommand identifiers:

0     = start_app
1     = get_app_salted_hash
65533 = software_update
65535 = restart

Original firmware update remote path:
/path/to/fw

Salted hash protocol:

- ExecuteCommand service version 1.3.
- Command identifier: 1.
- Parameter: exactly four salt bytes.
- Salt interpreted as little-endian uint32.
- Successful response status: 0.
- Response output: 32 SHA256 bytes.

Application memory range:
__flash_start through the end of the firmware descriptor.

Host calculation:

hashlib.sha256(salt + firmware).digest()

Unlike the static descriptor fingerprint, this
calculation includes the complete descriptor.

Hardware verification:

DEVICE VERIFIED
Firmware size: 212992
Salt: 1da312e9

Expected SHA256:
d8dbe84cd0a1c3d13bd3b040d3ce5b53a5d9cab42108fffc4ec3afdc0c66e99f

Received SHA256:
d8dbe84cd0a1c3d13bd3b040d3ce5b53a5d9cab42108fffc4ec3afdc0c66e99f

Response status: 0
Received bytes: 32
FULL SHA256 MATCH: True

Confirmed:
- Original backup matches the installed application.
- Complete application area verification works.
- Firmware descriptor is included.
- Host-side salted hash implementation is correct.
- Full 256-bit verification is available over CAN.

This method can be integrated into flash_anfc_safe.py
for firmware validation after updates and recovery.

Limitations:
- Tested against the running original application.
- Salted hash support in Kocherga remains untested.
- Bootloader memory itself is not covered.
- Independent recovery remains to be demonstrated.
- Actual firmware transfer remains untested.

No firmware flashed.
No commit or push.

## 23. STEPS 68-69b - Bootloader salted hash test

Date: 2026-12-13

Controlled entry into Kocherga reproduced successfully.

Mode: 3
Health: 1
State: BootCancelled

STEP 69 failed because Subscriber.receive()
requires a monotonic_deadline argument in
PyCyphal 1.27.1.

Correction:
Use Subscriber.receive_for(1.0).
Explicitly close the heartbeat subscriber.

STEP 69b hardware result:

BOOTLOADER VERIFIED
Firmware size: 212992
Salt: 5a56e0a0
Expected SHA256:
b7742f9e028823dcfab7923f0093c282591713a2c2c2450fbcf0828615ca4c9f

ExecuteCommand: 1
Response status: 3 (BAD_COMMAND)
HASH REQUEST FAILED

Conclusion:
The current ANFC Kocherga bootloader rejects
the get_app_salted_hash command.

Do not repeat this unsupported command.

Proposed post-update verification:
1. Verify bootloader GetInfo and UID.
2. Compare the expected 64-bit fingerprint prefix.
3. Start the application.
4. Verify the complete salted SHA256.
5. Perform functional NFC regression tests.

Full SHA256 verification before application startup
is not available through the tested command.

Next test:
ExecuteCommand start_app (0).

No firmware flashed.
No commit or push.

## 24. STEPS 71-75 - Controlled bootloader exit

Date: 2026-12-13

RESULT: SUCCESS.

STEP 71:
GetInfo timeout.
START_APP was not transmitted.

STEP 71b:
GetInfo succeeded on second attempt.
Original firmware fingerprint verified.
START_APP transmitted once.
No response received.
Bootloader remained in BootCancelled.

STEPS 72-73:
Prusa source code investigation.

Source:
src/puppy/xbuddy_extension/cyphal_application_impl.hpp

Confirmed:
- START_APP command identifier is 0.
- START_APP is used in BootCancelled state.
- Prusa marks start_app_sent only after success.
- ExecuteCommand requests are retransmitted
  after the configured response timeout.

STEP 74:
Implemented bounded command retransmission.
Continuous heartbeat monitoring.
Maximum three START_APP attempts.
Same Cyphal client reused.
Retransmission stopped on application startup
or unexpected bootloader state.

Hardware result:

START_APP attempt 1
Response: None

START_APP attempt 2
Response status: 0

HEARTBEAT uptime=408 health=0 mode=3
NODE ID 2 ASSIGNED
HEARTBEAT uptime=1 health=0 mode=1
APPLICATION HEARTBEAT DETECTED

STEP 75:
Full firmware integrity verification after startup.

DEVICE VERIFIED
Firmware size: 212992
Salt: 868940ed

Expected SHA256:
cf727c159e09e8575df4146771b5f324d3fa9ff09423ecb5fb260534216f0e3a

Received SHA256:
cf727c159e09e8575df4146771b5f324d3fa9ff09423ecb5fb260534216f0e3a

Response status: 0
FULL SHA256 MATCH: True

Confirmed:
- Controlled software entry into Kocherga.
- Controlled software exit from Kocherga.
- START_APP command works.
- Bounded retransmission works.
- Dynamic node allocation works after startup.
- Original firmware remains intact.
- No power cycle required.

Unconfirmed hypothesis:
Initial request timeouts may be related to
Cyphal transfer-ID synchronization between
independent host script executions.

Implementation requirements for safe flasher:
- Persistent Cyphal clients during each session.
- Bounded command retransmission.
- Continuous heartbeat monitoring.
- Explicit client and subscriber cleanup.
- Device identity verification.
- Bootloader fingerprint verification.
- Full salted SHA256 after application startup.

Remaining safety requirements:
- Bootloader access without a working application.
- Actual firmware transfer and recovery validation.
- Original NFC-V functional regression.
- Experimental NFC-A register validation.

No firmware flashed.
No commit or push.

## 25. STEPS 77-88 - Independent recovery investigation

Date: 2026-12-13

Objective:
Establish a recovery mechanism independent of
a functional ANFC application.

### Kocherga investigation

Prusa documentation:
doc/core-one-l/electronics.md

Prusa explicitly documents the use of a modified
Kocherga bootloader.

Upstream reference repository:
https://github.com/Zubax/kocherga

Local reference directory:
~/Projects/prusa-nfc-test/Kocherga-reference

Relevant source:
kocherga/kocherga.hpp

Confirmed in upstream implementation:
- linger prevents automatic application startup.
- reset(false) selects BootCanceled.
- reset(true) selects BootDelay.
- beginUpdate() immediately calls backend.beginWrite().
- Failed file transfers can return to BootCanceled.
- START_APP command 0 is not handled by the
  examined upstream ExecuteCommand implementation.

The Prusa variant supports START_APP, as demonstrated
by the previous hardware tests.

No equivalent linger configuration was found
in the examined Prusa application sources.

SAFETY DECISION:
Do not deliberately initiate an incomplete firmware
update to prevent application startup.
Flash memory could already be altered by beginWrite().

### Watchdog investigation

Relevant sources:
src/device/multi_watchdog.cpp
src/puppy/honeybee_shared/cyphal_node.hpp
src/puppy/anfc/CMakeLists.txt
src/puppy/anfc/config/stm32c0xx_hal_conf.h

Confirmed:
- ANFC includes MultiWatchdog.
- Cyphal application task creates a software watchdog.
- Cyphal application task periodically kicks it.
- STM32 HAL configuration enables the IWDG module.
- No explicit hardware watchdog initialization
  was identified in the examined ANFC sources.

Baseline linker map:
anfc-baseline/firmware.map

Relevant symbols:
device::MultiWatchdog::refresh
device::MultiWatchdog::list

No explicit hardware watchdog initialization
or refresh functions were identified in the map.

Limitations:
- Compiler optimization may affect symbol visibility.
- The map belongs to the locally compiled baseline.
- Bootloader watchdog configuration remains unknown.
- MCU option bytes have not been inspected.

CONCLUSION:
Watchdog-based recovery is not demonstrated.
Do not rely on it for experimental firmware safety.

### SWD hardware recovery

MCU: STM32C092KCUX

Prusa configuration:
src/puppy/anfc/nfc_stm32c0.ioc

Confirmed pin assignments:
PA13 = DEBUG_SWDIO
PA14 = DEBUG_SWCLK

Still to determine:
- Physical SWD test pads on ANFC PCB.
- NRST connection.
- Target reference voltage.
- Debug access and readout protection status.
- Complete physical flash backup feasibility.
- Hardware recovery procedure.

No firmware flashed.
No hardware modifications.
No commit or push.

## 26. STEPS 92-93 - Independent cold bootloader access

Date: 2026-12-13

RESULT: SUCCESS.

Cold power-on bootloader interception via CAN FD.

PnP requested: 65535
Node ID assigned: 2
Hardware version: 51.17
Software version: 0.0
Device UID: <ANFC_UID>
Device name: cz.prusa3d.honeybee.nfc
Firmware fingerprint: 0x5F49E261DEC22955

COLD BOOTLOADER CONTACT: SUCCESS

Confirmed:
- Bootloader reachable independently of application.
- Dynamic node allocation works during cold startup.
- GetInfo works before application startup.
- Original firmware fingerprint verified.
- No hardware disassembly required.

Remaining limitation:
Actual firmware transfer and recovery not yet tested.

Decision:
Stop SWD and watchdog investigations.
Proceed with CAN-based firmware update implementation.

No firmware flashed.
No commit or push.

## 27. STEPS 94-98 - Original firmware reinstallation

Date: 2026-12-13

RESULT: SUCCESS.

New tool:
~/Projects/prusa-nfc-test/flash_anfc_safe.py

Original flash_anfc.py preserved.

Offline validation:
- Image size: 212992 bytes.
- SHA256 verified.
- Firmware descriptor verified.
- Fingerprint: 0x5F49E261DEC22955.
- 832 data blocks reconstructed successfully.
- EOF response verified.

Hardware flash explicitly authorized by user.

Update command accepted on first attempt.
All 832 blocks transferred.
Transfer progress: 100%.
EOF requested.
Automatic application startup.
Dynamic node allocation successful.

FULL SHA256 MATCH: True
ORIGINAL FIRMWARE VERIFIED

Functional regression:
- Spectrum The Filament PLA.
- UID: E004010866073472.
- 315 bytes read successfully.
- Complete JSON decoding successful.
- Tag removal and repeated detection successful.
- Reader terminated cleanly.

CONCLUSION:
Original ANFC firmware reinstallation over CAN FD
is demonstrated and functionally verified.

No PCB disassembly.
No SWD programmer.
No bootloader modification attempted.
No additional hardware required.

Remaining tasks:
- Validate cold recovery firmware transfer.
- Enable experimental firmware selection.
- Test NFC-A REQA/ATQA with Bambu Lab tag.
- Verify continued OpenPrintTag functionality.

Cold bootloader contact is proven, but cold recovery
firmware transfer remains untested.

No commit or push.

## 28. STEP 100 - Cold firmware recovery

Date: 2026-12-13

RESULT: SUCCESS.

Cold bootloader interception: SUCCESS.
PnP requested: 65535.
Bootloader identity verified.
Update accepted on first attempt.
All 832 firmware blocks transferred.
212992/212992 bytes.
EOF confirmed.
Automatic application startup.
FULL SHA256 MATCH: True.
ORIGINAL FIRMWARE VERIFIED.

Independent CAN FD firmware recovery demonstrated
from cold power-on with a valid installed application.

No PCB disassembly.
No SWD programmer.
No application command required.
No additional hardware.

Recovery with an actually corrupted application
has not been tested.

Decision:
Proceed to experimental NFC-A firmware testing.
Preserve the original recovery tool unchanged.

No commit or push.

## 29. STEPS 101-106 - First experimental NFC-A firmware

Date: 2026-12-13

Experimental firmware SHA256:
4a1369b9fcba7a65787d1e7f02f8fa20e92dcce8f365cfc4b332619eab8c5912

Fingerprint: 0x232D16796DD116A7

Experimental flasher:
flash_anfc_experimental.py

Original recovery tool preserved.

Experimental firmware installation:
- Explicitly authorized by user.
- All 832 blocks transferred successfully.
- Automatic application startup.
- FULL SHA256 MATCH: True.
- EXPERIMENTAL FIRMWARE VERIFIED.

NFC-A startup diagnostic:

NFC firmware starting
NFC-A antenna 1: error=9

Error definition:
src/module/nfc/nfcv/include/nfcv/error.hpp

Error 9 = nfcv::Error::no_response.

Application remained operational.
Heartbeat health=0, mode=1.

NFC-V regression:
- Spectrum The Filament PLA.
- UID E004010866073472.
- 315 bytes read successfully.
- Complete JSON decoding.
- Tag removal and repeated detection successful.

Confirmed:
- Experimental firmware runs on actual hardware.
- NFC-A diagnostic executes without observed crash.
- NFC-V configuration restoration works in tested conditions.
- OpenPrintTag functionality preserved.

Remaining problem:
No ATQA response from Bambu Lab tag.

Next investigation:
Compare NFC-A register configuration and REQA
transmission sequence against STMicroelectronics
reference implementation.

No commit or push.

## 30. STEPS 108-129 - RFAL comparison and experimental V2

Date: 2026-12-13

Reference implementation:
ST25R3916-reference, ST25R3916B configuration.

Confirmed matching settings:
- NFC-A mode: 0x08.
- OOK modulation.
- Automatic RX CRC disabled.
- Correlator receiver selected.
- RX_CONF1: 0x08.
- RX_CONF2: 0xED.
- RX_CONF3: 0x00.
- RX_CONF4: 0x00.
- CORR_CONF1: 0x51.
- CORR_CONF2: 0x00.
- AGC enabled.

Interrupt handling preserves unconsumed events.

Actual Prusa build options:
- AWS: NO_AWS.
- Modulation: 100 percent (OOK).
- Enabled antenna: antenna_2.

V1 firmware and driver backed up in:
anfc-experimental-v1/

V2 changes:
- Preserve original TX_DRIVER configuration.
- Preserve original AWS configuration.
- MRT increased from 0x04 to 0x0E.
- NRT increased from 0x0052 to 0x0200.

V2 build:
RAM: 28824 bytes (93.83%).
FLASH: 90140 bytes (42.35%).

SHA256:
c0fa23ed580d72fad87c05b980934cd186ef215f8ded0596cd4d39979471ea7b

Fingerprint: 0xC6D94A69A97D0564

Dedicated flasher:
flash_anfc_v2.py

Flash explicitly authorized.
All 832 blocks transferred.
Full SHA256 verification successful.

Reusable diagnostic monitor:
monitor_nfca.py

NFC-A result:
NFC-A antenna 1: error=9 (no_response).

Heartbeat remained healthy and operational.

NFC-V regression:
Two successful 315-byte OpenPrintTag reads.
Complete JSON decoding.
Tag removal and repeated detection successful.

Conclusion:
V2 changes did not resolve NFC-A detection.
OpenPrintTag functionality preserved.
Root cause remains unknown.

Next strategy:
Instrument actual register values, interrupt status
and FIFO status.
Test both REQA and WUPA.
Use a known working NFC-A reference tag.

V2 currently installed.
Original firmware and V1 preserved.
No commit or push.

## 31. STEPS 131-132 - FIRST SUCCESSFUL NFC-A DETECTION

Date: 2026-12-13

Firmware: Experimental V2.
Test device: Samsung Galaxy S22+.
Android NFC card emulation (HCE).

RESULT: SUCCESS.

Diagnostic output:
NFC-A antenna 1: ATQA=04 00

Confirmed on physical Prusa ANFC hardware:
- ISO14443-A REQA transmission.
- Valid two-byte ATQA reception.
- NFC-A receiver operational.
- Application remains stable.
- Existing NFC-V OpenPrintTag functionality preserved.

The user suggested testing an alternative NFC-A
device to eliminate Bambu spool tag positioning
and coupling as possible causes.

This test successfully demonstrated NFC-A detection.

Bambu Lab tag detection remains unresolved.
RF coupling and tag positioning are now primary
suspects, but not yet confirmed as the root cause.

Next objectives:
- Detect the Bambu Lab tag.
- Implement NFC-A anticollision.
- Implement UID acquisition and card selection.
- Investigate MIFARE Classic communication.

No additional hardware.
No PCB modification.
No new firmware flash.
No commit or push.

## 32. STEPS 133-153 - EXPERIMENTAL V3 ON-DEMAND NFC-A

Date: 2026-12-13

STATUS: SUCCESS - HARDWARE VALIDATED.

### Objective

Remove the requirement to power-cycle the ANFC
board before every NFC-A diagnostic attempt.

### Implementation

- Reuse the existing NFCTask job queue.
- Add NFCTask::enqueue_diagnostic().
- Save the current NFC-V backend configuration.
- Temporarily disable the NFC-V radio.
- Execute the existing V2 NFC-A diagnostic.
- Automatically restore the previous configuration.
- Override ANFCNode::execute_command().
- Introduce experimental Cyphal command 0x504E (20558).
- Remove the automatic startup diagnostic.
- Remove the startup PnP readiness flag.
- Preserve the V2 RF driver without changes.
- No additional FreeRTOS tasks or queues.
- No bootloader modifications.

Modified source files:
- nfc_task.hpp
- nfc_task.cpp
- cyphal_anfc_node.hpp
- cyphal_anfc_node.cpp
- main.cpp

### V2 backup

Directory:
~/Projects/prusa-nfc-test/anfc-experimental-v2/

V2 firmware SHA256:
c0fa23ed580d72fad87c05b980934cd186ef215f8ded0596cd4d39979471ea7b

V2 binary, affected sources and host scripts preserved.

### V3 build

Build directory:
Prusa-Firmware-Buddy/build-nfca-v3/

Build result: SUCCESS.

RAM: 28808 / 30720 bytes (93.78%).
Static RAM region remaining: 1912 bytes.
RAM reduction compared with V2: 16 bytes.
FLASH: 90228 / 212864 bytes (42.39%).
FLASH increase compared with V2: 88 bytes.
Firmware descriptor: 128 bytes.
Binary size: 212992 bytes.

SHA256:
4b685cbdb6605c5d046089acb3bbd45abf856c35b82954513b083591f6467b26

Puppy fingerprint:
6acc19c09f915f7d9ae0de061799645706b9eda65daadfcb54408a18ec1c9075

Cyphal image CRC:
0x7D5F919FC019CC6A

Descriptor validation: SUCCESS.

### Host tools

New files:
- flash_anfc_v3.py
- monitor_nfca_v3.py

Original tools preserved.

V3 flasher validates the expected V2 starting image.
Offline file server validation: SUCCESS.
Data blocks: 832.
EOF response validation: SUCCESS.

### Firmware installation

Software restart into Kocherga: SUCCESS.
BootCancelled: health=1, mode=3, vssc=0.
Update accepted on first request.
Transfer: 212992/212992 bytes.
Application startup: SUCCESS.
Full salted SHA256 verification: MATCH.

### Interactive NFC-A hardware test

Samsung Galaxy S22+ with NFC card emulation.

Test 1: ATQA=04 00, 92 ms.
Test 2: ATQA=04 00, 94 ms.
Test 3: error=9, 94 ms.
Test 4: error=9, 97 ms.

Negative testing without the phone confirmed.
Error 9 corresponds to no_response.
All tests executed without power-cycling the board.
CTRL+C termination: SUCCESS.

The Cyphal command response acknowledges queue
acceptance, not the actual RF detection result.
The RF result is delivered through diagnostic logs.

### NFC-V OpenPrintTag regression

Tested immediately after NFC-A diagnostics,
without disconnecting the power supply.

UID: E004010866073472.
Material: The Filament PLA.
Brand: Spectrum Fillament.
Payload: 315 bytes.

First detection and complete decoding: SUCCESS.
Spool removal detection: SUCCESS.
Second detection and complete decoding: SUCCESS.
Clean reader termination: SUCCESS.

### Operating commands

Interactive NFC-A diagnostic:

cd ~/Projects/prusa-nfc-test
PYTHONPATH="$PWD/generated" .venv/bin/python -u monitor_nfca_v3.py

ENTER: repeat NFC-A detection.
CTRL+C: terminate monitor.

Normal OpenPrintTag reader:

cd ~/Projects/Phoenix-OpenTag/host/prusa_nfc
PYTHONPATH="$HOME/Projects/prusa-nfc-test/generated" ~/Projects/prusa-nfc-test/.venv/bin/python prusa_nfc_reader.py

### Remaining work and limitations

- Bambu Lab tag detection.
- NFC-A anticollision.
- UID acquisition and card selection.
- MIFARE Classic communication.
- Runtime stack high-water measurements.
- Extended stability testing.

V3 currently installed and operational.
Original firmware, V1 and V2 preserved.
No hardware modifications.
No commit or push.


## 33. STEPS 155-173 - V4 FIFO DIAGNOSTICS AND PASSIVE NFC-A VALIDATION

Date: 2026-12-13

### Initial Bambu testing with V3

33 detection attempts:
- 32 no_response errors (9).
- 1 response_invalid_size error (10).
- No valid ATQA.

Error 10 occurred after successful TX_END,
RX_START and RX_END interrupt waits.
The FIFO length was different from two bytes.
The origin of the received signal remains unknown.

### V3 backup

Directory:
~/Projects/prusa-nfc-test/anfc-experimental-v3/

Firmware binary, driver source, host scripts
and complete tracked source patch preserved.

### V4 implementation

Modified file:
src/module/nfc/nfc_st25r39xxb/ST25R39XXB.cpp

Changes restricted to NFC-A FIFO diagnostics:
- FIFO byte count.
- Raw FIFO_STATUS1 and FIFO_STATUS2.
- Last-byte bit count.
- FIFO overflow and underflow.
- NP status bit.
- Capture of up to eight FIFO bytes.

Zero padding is not received data.
FIFO diagnostics are emitted after successful
receive-end processing.

No RF configuration changes.
No timing changes.
No additional tasks or queues.
Existing interactive V3 monitor retained.

### V4 build and installation

Build directory:
Prusa-Firmware-Buddy/build-nfca-v4/

RAM: 28808 / 30720 bytes (93.78%).
Static RAM region remaining: 1912 bytes.
FLASH: 90524 / 212864 bytes (42.53%).
FLASH increase compared with V3: 296 bytes.
Binary size: 212992 bytes.

SHA256:
0a7b0188e78942b5ae9dd76b32178c7d33f07dfab3847a9c76ca52a500bd650d

Puppy fingerprint:
d7a620f29061238ca2d51271a24980c029944918b7d8908377154413a7cc8503

Cyphal image CRC:
0x8C236190F220A6D7

New host tool:
flash_anfc_v4.py

Offline validation: SUCCESS.
Firmware transfer: SUCCESS.
Application startup: SUCCESS.
Full salted SHA256 verification: MATCH.

### Samsung reference test

Samsung Galaxy S22+ in NFC card emulation mode.

Six attempts:
- Three valid ATQA responses.
- Three no_response results.

Successful responses:
ATQA: 04 00
FIFO length: 2
FIFO_STATUS1: 02
FIFO_STATUS2: 00
Last bits: 0
Underflow: 0
Overflow: 0
NP: 0

V4 FIFO diagnostic output validated.

### Independent Bambu tag identification

Reader: Samsung Galaxy S22+.
Application: NFC Tools.

Chip identification: NXP MIFARE Classic 1K.
Protocol: ISO14443-3A.
UID: 1E:B1:EF:B4.
ATQA: 0x0004.
SAK: 0x08.
Memory: 1024 bytes.
16 sectors, four blocks per sector.

The Bambu tag is operational.

The user located the approximate reading area
on the spool using the smartphone.

V4 Bambu tests:
- Initial two attempts: no_response.
- Further 24 positioning attempts: no_response.
- No valid ATQA.
- Error 10 was not reproduced.

### First successful passive NFC-A detection

Two additional passive tags were independently
identified using NFC Tools.

Reference tag A:
MIFARE Classic 1K key fob.
UID: A3:0D:C2:A2.
ATQA: 0x0004.
SAK: 0x08.
Approximate external diameter: 30 mm.

Reference tag B:
NXP NTAG215 adhesive tag.
UID: 04:D1:7C:52:F2:6C:80.
ATQA: 0x0044.
SAK: 0x00.
Approximate external diameter: 30 mm.

Both passive tags successfully detected
by the physical Prusa ANFC board.

MIFARE Classic:
ATQA=04 00.

NTAG215:
ATQA=44 00.

Both successful responses:
FIFO length: 2.
FIFO_STATUS1: 02.
FIFO_STATUS2: 00.
Last bits: 0.
Underflow: 0.
Overflow: 0.
NP: 0.

Multiple attempts were necessary.

### RF coupling observations

The user reports that both passive reference
tags are detected only near the outer edge
of the Prusa antenna and at close proximity.

Detection at other tested heights was unsuccessful.

Exact detection distances were not measured.
External tag diameter does not establish
the actual antenna coil diameter.

Confirmed:
- NFC-A works with passive tags.
- MIFARE Classic 1K detection is supported.
- NTAG215 detection is supported.
- Passive tag detection is position-dependent.

Not yet confirmed:
- Whether antenna geometry is the primary limitation.
- Whether transmitter or receiver optimization
  can improve detection range.
- Whether the Bambu tag can be detected reliably.

### NFC-V regression

Spectrum The Filament PLA OpenPrintTag.
UID: E004010866073472.
Payload: 315 bytes.

First detection and decoding: SUCCESS.
Spool removal detection: SUCCESS.
Second detection and decoding: SUCCESS.

### Next investigation

Evaluate NFC-A RF optimization systematically:
- Transmitter field amplitude.
- Receiver sensitivity and gain.
- Correlator settings.
- Receiver timing.
- REQA versus WUPA.

Change one parameter at a time.
Preserve existing NFC-V performance.
Use both passive reference tags for comparison.

NFC-A anticollision, UID acquisition and
MIFARE Classic memory access remain unimplemented.

V4 currently installed and operational.
Original firmware, V1, V2 and V3 preserved.
No hardware modifications.
No additional hardware purchased.
No commit or push.

