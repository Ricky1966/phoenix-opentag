# Prusa ANFC standalone reader — hardware setup

This guide describes the working Phoenix OpenTag prototype tested on a Kubuntu Linux host on 12 December 2026. The original Prusa ANFC board communicates through a USB-CAN FD adapter; it does not require a separate Prusa printer for operation. No additional relay or MOSFET was used in this setup.

## Alternative adapter (2026-12-17)

The [BIGTREETECH U2C V2.1 single-USB setup](U2C_CAN_FD.md) has also passed a standalone ANFC OpenPrintTag read and decode test. It uses Candlelight 2.5 CAN FD firmware, direct USB-derived 5 V power and 125000/125000 bit/s. The SH-C31A hardware, wiring and photographs below remain valid for the earlier prototype.

## Bill of materials

| Component | Identification |
| --- | --- |
| NFC reader | Original Prusa FDM-M-NFC (ANFC), from the CORE One/L OpenPrintTag upgrade family |
| USB-CAN FD adapter | DSD TECH SH-C31A, based on CANable 2.0 |
| USB breakout | XY-USB4, USB 4-in-1 to 2.54 mm DIP, 8 pins; USB-A male/female, USB-C and Micro USB |
| Power adapter | QIANRENON Micro USB male to two-position screw terminal, advertised 5 V / 3 A |
| Cable | Original Prusa four-conductor cable |
| Ground jumper | One additional wire (black in this prototype) |
| Mount | 3D-printed antenna support |

The 3 A marking is the power adapter's advertised rating, not the current available from the host USB port or the measured consumption of the reader.

## Wiring

**WARNING: The original Prusa cable uses blue for +5 V and red for GND. Do not assume conventional power wire colours. Verify polarity before applying power.**

The following connections were confirmed by the builder on the working prototype.

| Wire | Signal | Connection |
| --- | --- | --- |
| Blue (original) | +5 V | Positive terminal of the Micro USB power adapter |
| Red (original) | GND | Negative terminal of the Micro USB power adapter |
| Black (original) | CAN-L | SH-C31A CAN-L terminal |
| Green (original) | CAN-H | SH-C31A CAN-H terminal |
| Black (additional jumper) | GND | Micro USB negative terminal to SH-C31A centre GND terminal |

The additional black jumper was selected simply because that wire was available. It is not part of the original Prusa cable and must not be confused with the original black CAN-L wire. Both the red wire and the additional black jumper connect to the negative terminal of the Micro USB adapter.

![Functional wiring diagram](images/wiring-diagram.svg)

The XY-USB4 plugs into the host USB-A port. The SH-C31A plugs into its USB-A female socket; the two-terminal Micro USB power adapter plugs into the Micro USB socket. The reader receives 5 V through the power adapter, while CAN-H, CAN-L and the explicit common ground connect to the SH-C31A. The breakout is used for USB pass-through and power extraction, not as a CAN interface.

### Prusa connector orientation

![Original Prusa four-wire connector](images/prusa-anfc-connector.webp)

With the connector oriented exactly as in the photograph (wires to the right, locking feature facing the viewer), the observed wire order from top to bottom is blue (+5 V), red (GND), green (CAN-H), black (CAN-L). This is a visual orientation reference, not official pin numbering. The connector manufacturer and pitch have not been verified.

![Prusa FDM-M-NFC board installed on its support](images/prusa-anfc-board.webp)

The board is marked `PRUSA FDM-M-NFC`. The antenna cable is connected to the socket marked `ANT2` in the tested assembly. The photograph shows the original reader and its powered indicator LEDs.

### USB-CAN FD adapter

![Working USB breakout, Micro USB power adapter and SH-C31A wiring](images/usb-can-fd-wiring.webp)

With the SH-C31A oriented as in the photograph (USB plug at the top, component side facing the viewer, terminal block at the bottom), the terminals from left to right are CAN-L, GND, CAN-H.

![Switch positions on the working SH-C31A](images/usb-can-switches.webp)

- BOOT: upper position in the close-up; normal operation (OFF) is consistent with the successful CAN communication.
- R120: opposite/lower position in the close-up. The builder expects the 120 ohm termination to be enabled, but this has not been confirmed by a resistance measurement.
- The ANFC's own termination has not been electrically verified in this setup. Do not infer the total bus termination from the switch position alone.

For electrical verification, disconnect all power and isolate the dongle from the bus before measuring resistance across its CAN-H and CAN-L pins. A reading near 120 ohms indicates that its internal termination is engaged. Check both bus ends for a complete installation.

## Bring-up and safety

1. Disconnect USB power before installing or changing any wiring.
2. Verify the polarity of the two-position power adapter with a multimeter before connecting the reader. Confirm blue goes to +5 V and red goes to GND.
3. Connect CAN-L, CAN-H and the additional common-ground jumper as shown above. Confirm there are no short circuits or exposed loose strands.
4. Check that the adapter is set for normal operation, and verify termination appropriate to the bus. Keep the CAN pair short and preferably twisted together.
5. Connect USB power. Check that the host port can supply the combined current of the reader and adapter; actual current consumption has not yet been measured for this guide. Do not connect a second power source to the same USB power rail without a suitable power arrangement.
6. Configure SocketCAN as in the [software README](README.md). The working test used `can0`, arbitration bitrate 125000, data bitrate 126000, CAN FD enabled and BRS disabled in the Python transport.

The tested host was Kubuntu. Operation on the Phoenix CB1 ARM64 controller, cold-start behaviour, long-duration stability, and read range are separate validation tasks. No assertion is made here about other board revisions or cable colour assignments.
