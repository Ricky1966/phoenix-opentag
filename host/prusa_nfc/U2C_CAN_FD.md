# Prusa ANFC with BIGTREETECH U2C V2.1 — CAN FD

**Hardware checkpoint: 2026-12-17 — PASS on Kubuntu.**

The original Prusa ANFC (FDM-M-NFC) was successfully powered and operated using a BIGTREETECH U2C V2.1 with the third-party Elmue Candlelight 2.5 firmware. The existing Phoenix OpenTag Python reader and shared decoder required no changes. The test used a single host USB connection for power and data. This is an alternative to the [DSD TECH SH-C31A setup](HARDWARE.md), not a replacement requirement.

> [!CAUTION]
> Firmware flashing and electrical wiring are experimental and performed at your own risk. Verify the board revision and MCU, disconnect the ANFC and any other CAN devices before flashing, and preserve the original firmware. Never connect an external supply to VIN in this USB-powered arrangement. The Prusa cable has non-standard power colours.

## 1. Baseline and firmware backup

Tested adapter: BIGTREETECH U2C V2.1; STM32G0B1-targeted firmware. Host: Kubuntu, Linux SocketCAN `gs_usb`, `dfu-util 0.11`. Original USB ID: `1d50:606f`. The original firmware identified its runtime upgrade interface as `budgetcan firmware upgrade interface`. It supported classic CAN but rejected CAN FD with `Error: requested control mode FD not supported.`

With the ANFC disconnected, unplug the U2C, hold BOOT, reconnect the USB-C data cable, then release BOOT. Confirm actual DFU mode rather than `Found Runtime`:

```bash
sudo dfu-util -l
```

Observed `0483:df11`, alternate settings 0, 1 and 2, each reporting `@Internal Flash /0x08000000/64*02Kg`. The reported flash area is 128 KiB. Only one DFU device should be connected during this procedure.

Read the original internal flash twice, then compare the results:

```bash
sudo dfu-util -d 0483:df11 -a 0 -s 0x08000000:131072 -U ~/BTT_U2C_V21_original_firmware.bin
sudo dfu-util -d 0483:df11 -a 0 -s 0x08000000:131072 -U ~/BTT_U2C_V21_verify.bin
sha256sum ~/BTT_U2C_V21_original_firmware.bin ~/BTT_U2C_V21_verify.bin
```

Both reads completed successfully (131072 bytes each) and produced the identical SHA-256:

```text
3419788469cd6a5da9c0f44e55019f16753fada2ae12a2935aa51ff367901eff
```

This hash identifies the specific tested board's backup; other boards need their own backups and may have different hashes. Keep copies in a safe location. No factory firmware binary is distributed here.

## 2. Install Candlelight 2.5

Upstream: [Elmue/CANable-2.5-firmware-Slcan-and-Candlelight](https://github.com/Elmue/CANable-2.5-firmware-Slcan-and-Candlelight). This is third-party firmware, not the stock BTT firmware. Use the Candlelight build (SocketCAN), not the SLCAN build, and confirm the exact hardware target.

```bash
git clone --depth 1 https://github.com/Elmue/CANable-2.5-firmware-Slcan-and-Candlelight.git ~/Projects/CANable-2.5-firmware
file "$HOME/Projects/CANable-2.5-firmware/Binary Files/Candlelight2.5 - BigTreeTechU2C - STM32G0B1.dfu"
```

The tested file was reported as an STM DfuSe image for `0483:DF11`, 44411 bytes. The exact upstream git revision and image SHA-256 were not captured during the test; record them for repeatability before future installations. File names and builds may change upstream.

With the adapter still in DFU mode and the ANFC disconnected, the following command successfully programmed the tested board:

```bash
sudo dfu-util -d 0483:df11 -c 1 -i 0 -a 0 -D "$HOME/Projects/CANable-2.5-firmware/Binary Files/Candlelight2.5 - BigTreeTechU2C - STM32G0B1.dfu"
```

One image, one element at `0x08000000`, 44118 payload bytes; erase and download both completed at 100%. The informational message `Multiple alternate interfaces for DfuSe file` did not prevent successful programming. Unplug and reconnect USB without BOOT to start the new firmware.

## 3. SocketCAN

Check that the U2C is the intended `can0` device. If it is already up, bring it down before reconfiguring. These commands were successful after flashing:

```bash
sudo ip link set can0 type can bitrate 125000 dbitrate 125000 fd on
sudo ip link set can0 up
ip -details link show can0
```

| Parameter | Original firmware | Candlelight 2.5 |
| --- | --- | --- |
| Driver | gs_usb | gs_usb |
| Controller clock | 64 MHz | 60 MHz |
| CAN FD configuration | Rejected | Accepted |
| MTU with FD enabled | Not available | 72 (Linux SocketCAN frame structure) |
| Arbitration / data bitrate | FD unavailable | 125000 / 125000 bit/s |
| Sample point, both phases | — | 0.875 |
| State after activation | — | ERROR-ACTIVE |
| Error counters at initial inspection | — | TX 0 / RX 0 |

The 126000 data bitrate workaround documented for the earlier SH-C31A setup was not needed here. PyCyphal still uses a 64-byte CAN FD payload MTU and `disable_brs=True`. BRS is disabled in the Python transport, not by the `ip` command.

## 4. Single-USB wiring

Disconnect all power before changing wiring. The tested arrangement uses the U2C's USB-derived VUSB rail for ANFC power and its green screw terminal block for ground and CAN. The blue power wire is separate; a complete four-pin JST cable is not needed.

| Original ANFC cable colour | Signal | U2C connection |
| --- | --- | --- |
| Blue | +5 V | Verified USB-derived VUSB supply point |
| Red | GND | Green terminal marked GND |
| Green | CAN-H | Green terminal marked CAN_H |
| Black | CAN-L | Green terminal marked CAN_L |
| — | VIN | Leave unconnected |

**Blue is +5 V and red is ground on this particular original cable.** Do not assume the same colour coding on other cables. Identify pins using the PCB markings and [official U2C documentation](https://github.com/bigtreetech/docs/blob/master/docs/U2C.md), not terminal order inferred from an image.

The builder confirmed a 5.17 V supply reading and observed a steady LED plus a blinking LED on the powered ANFC. The initially measured 0.67 V point was not suitable as a power source. The precise VUSB header pin/jumper position used was not recorded unambiguously; identify the source with a multimeter before connecting any antenna. Do not short jumper pins with probes or feed USB VBUS from an external supply. Verify voltage at the ANFC under load, current budget, connector security and CAN termination with power removed. Neither total bus termination nor current draw was measured during this checkpoint. Keep the CAN pair short and preferably twisted.

## 5. Hardware validation

Reconnecting USB recreated `can0` in the DOWN state. Repeat the SocketCAN configuration in section 3 after each reconnection as needed. `candump -L can0` then received repeated extended CAN FD frames with CAN ID `197FE50E`, consistent with the ANFC's anonymous Cyphal node-ID allocation traffic.

Stop candump with Ctrl+C and run the unchanged reader using the existing Python environment and generated DSDL modules:

```bash
(cd ~/Projects/Phoenix-OpenTag/host/prusa_nfc && PYTHONPATH="$HOME/Projects/prusa-nfc-test/generated" ~/Projects/prusa-nfc-test/.venv/bin/python prusa_nfc_reader.py)
```

Observed output (abbreviated):

```text
NODE ID ASSEGNATO
ANTENNA PRONTA
AVVICINA LA BOBINA
CTRL+C = USCITA
BOBINA RILEVATA: E004010866073472
BYTE LETTI: 315
DECODIFICA RIUSCITA
```

Decoded JSON included schema version 1, brand `Spectrum Fillament` (literal tag data), material `The Filament PLA`, diameter 1.75 mm, density 1.24023438 g/cm³, nominal and actual net full weight 1000 g, empty container weight 180 g, minimum nozzle temperature 210 °C, minimum bed temperature 50 °C and colour `#000000FF`.

PASS: USB enumeration, firmware flashing, CAN FD configuration, direct USB-derived antenna power, CAN FD reception, bidirectional Cyphal node allocation and initialization, complete 315-byte OpenPrintTag read, and existing JSON decoder. No new ANFC firmware flash or Python code changes were made in this U2C test.

## 6. Recovery procedure (documented, not tested)

If rollback is necessary, disconnect the ANFC and all other CAN hardware, enter DFU with BOOT as above, verify that the device and memory layout are correct and check the size and SHA-256 of your own original backup. The proposed raw-image restore command is:

```bash
sudo dfu-util -d 0483:df11 -a 0 -s 0x08000000 -D ~/BTT_U2C_V21_original_firmware.bin
```

This writes the entire saved 128 KiB flash region. Do not run it on a different board or with an unverified image. Read back the same region to a new file and compare hashes before reconnecting in normal mode. This restore has NOT been executed; only backup readback and the Candlelight flash have been validated. The backup covers the reported internal flash area, not MCU option bytes or other memory regions.

## 7. Remaining validation

- Record exact upstream firmware commit and binary SHA-256.
- Document the exact VUSB tap/header position and jumper setting with a clear close-up.
- Measure current, loaded supply voltage and bus termination.
- Repeat cold-start, USB reconnect and long-duration stability tests.
- Test ICODE SLIX2 21 × 21 mm and 50 × 50 mm tags, full read distance and different spool geometries.
- Validate on the Phoenix CB1 controller independently of the successful Kubuntu bench test.

## References

- [BIGTREETECH U2C hardware and DFU documentation](https://github.com/bigtreetech/docs/blob/master/docs/U2C.md)
- [Elmue Candlelight 2.5 firmware and manual](https://github.com/Elmue/CANable-2.5-firmware-Slcan-and-Candlelight)
- [dfu-util DfuSe usage](https://dfu-util.sourceforge.net/dfuse.html)
- [Existing Prusa ANFC software guide](README.md)
