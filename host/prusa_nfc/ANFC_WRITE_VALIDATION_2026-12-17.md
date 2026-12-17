# ANFC NFC-V writing and readback — 2026-12-17

## Hardware and scope

- Original Prusa ANFC board (FDM-M-NFC), experimental firmware with Cyphal diagnostics enabled; exact installed build fingerprint not established in this session.
- BIGTREETECH U2C V2.1, Candlelight 2.5 CAN FD firmware, USB-powered ANFC. See [U2C guide](U2C_CAN_FD.md).
- SocketCAN can0: nominal/data 125 kbit/s, FD enabled, BRS disabled.
- Commercial NXP ICODE SLIX2 square tags: 50 × 50 mm (UID E00401092BC2D40F), 21 × 21 mm (UID E0040109220D9387).

## Validated writing on 50 × 50 mm tag

1. Read all 316 user bytes and confirm they were zero.
2. Write block 0 with 12 34 56 78; Cyphal raw_write returned error=255 (NO_ERROR); read back identical bytes.
3. Restore block 0 to zero; verify all four bytes.
4. Construct a 316-byte test OpenPrintTag image from the 315-byte tests/fixtures/prusa_polyterra.bin fixture, replacing its instance UUID with a fresh UUID and appending FE terminator. Validate with the shared Phoenix decoder before writing.
5. Write nonzero four-byte blocks, leaving the Capability Container (block 0) and NDEF length (block 1) until last. Read back each written block. An initial run stopped after block 4 was accepted because the Python conversion of ASCII-compatible binary data returned a string.
6. Resume with the identical image and UUID after correcting RAW event conversion in memory. Confirm every existing block was either zero or identical to the expected image; skip matching blocks.
7. Compare all 316 user bytes against the intended image: exact match.
8. Read and decode 315 bytes (CC and NDEF through the declared NDEF length, excluding the FE terminator): success.
9. Restart reader in read-only mode with the temporary RAW conversion fix and independently read/decode the same 315 bytes: success, same UID and UUID.

No passwords, locks or protection commands issued. Block 79 (NXP counter) excluded from all write requests. No firmware changes were needed for the write test. Test image metadata is synthetic/reference data, not a measured inventory record.

### Result excerpt

```text
BOBINA RILEVATA: E00401092BC2D40F
VERIFICA 316 BYTE: OK
SCRITTURA OPENPRINTTAG E DECODIFICA RIUSCITE
```

Independent read:
```text
BYTE LETTI: 315
DECODIFICA RIUSCITA
```

| Field | Decoded value |
|---|---|
| instance_uuid | 23128642-c9bf-40a3-98dc-1644ee1a7b41 |
| brand / material | Polymaker / PolyTerra |
| filament diameter | 1.75 mm |
| density | 1.24023438 g/cm³ |
| nominal / actual full net weight | 1000 / 150 g |
| empty container weight | 150 g |
| minimum nozzle / bed temperature | 215 / 50 °C |
| color | #000000FF |

The 50 × 50 mm tag was previously detected on the opposite side of a spool in this session. A subsequent independent full read was requested in that geometry and succeeded; the submitted log does not independently establish placement or distance. No quantitative range or repeated write endurance claims are made.

## RAW conversion issue and tested workaround

PyCyphal to_builtin() may convert an ASCII-compatible uint8 array into a string. The existing read_raw() expects byte values. Preserve the typed array in get_event() immediately after the existing conversion and before acknowledging the event:

```python
data = pycyphal.dsdl.to_builtin(event)["data"]
raw = data.get("request_done", {}).get("result", {}).get("raw_read", {})
if "data" in raw:
    raw["data"] = list(event.data.request_done.result.raw_read.data)
```

This correction was injected into the reader at runtime and validated by the successful resumed write/readback and independent read. It has not yet been integrated into the committed reader or covered by dedicated regression tests. No production writer implementation is claimed.

Protocol reference: [RawWrite.1.0](https://github.com/prusa3d/Prusa-Firmware-Buddy/blob/7d9a6f1e13e723d64ddd2cb475d33060731418a8/src/can/data_types/prusa3d/nfc/request/RawWrite.1.0.dsdl) permits up to 114 bytes per request; the experiment used aligned four-byte writes only. ReaderError NO_ERROR = 255.

## Smaller tag — deferred investigation

21 × 21 mm SLIX2: UID detection and successful 64-byte RAW reads were observed, but communication is intermittent. Diagnostic logs include response_format_invalid, no_response and buffer_overflow during inventory (0x01), single-block read (0x20), and Get System Information (0x2B). Read failures occurred at different block addresses. At approximately 6–7 mm the errors persisted. No writes attempted. RF coupling, receiver settings and tag-specific behavior remain hypotheses; cross-check with PN5180 is pending.

## Follow-up

- Integrate and regression-test RAW conversion fix.
- Design reusable ANFC writer with explicit UID/blank checks, backup/recovery, protection handling and verified commit semantics comparable to [existing ESP32 writer](../../docs/tag-writing.md).
- Repeat and quantify far-side read tests, geometry and success rate; characterize 21 × 21 mm separately.
