import argparse
import asyncio
import hashlib
import secrets
from pathlib import Path

import pycyphal.application
from pycyphal.transport.can import CANTransport
from pycyphal.transport.can.media.socketcan import SocketCANMedia
from uavcan.node import GetInfo_1, ExecuteCommand_1_3, Heartbeat_1, ID_1
from uavcan.pnp import NodeIDAllocationData_2
from uavcan.file import Read_1_1

HOST = 1
TARGET = 2
import os
import re
UID = os.environ.get("ANFC_UID", "").lower()
if not re.fullmatch(r"[0-9a-f]{32}", UID):
    raise RuntimeError("Set ANFC_UID to the verified device UID")
NAME = "cz.prusa3d.honeybee.nfc"
REMOTE_PATH = b"/path/to/fw"
EXPECTED_SIZE = 212992
EXPECTED_CRC = 0x5F49E261DEC22955
EXPECTED_SHA = "1f00fff1608d28ec1835e871a7d692721fc2a16ce0f39ae3b7b424568e748ab1"

def load_image():
    image = Path(__file__).with_name("fw-anfc.bin").read_bytes()

    if len(image) != EXPECTED_SIZE:
        raise RuntimeError("Invalid image size")

    if hashlib.sha256(image).hexdigest() != EXPECTED_SHA:
        raise RuntimeError("Invalid image SHA256")

    descriptor = image[-128:]
    digest = hashlib.sha256(image[:-128]).digest()

    if descriptor[8:40] != digest:
        raise RuntimeError("Invalid firmware descriptor")

    if int.from_bytes(digest[:8], "little") != EXPECTED_CRC:
        raise RuntimeError("Invalid fingerprint")

    return image

def read_response(chunk):
    response = Read_1_1.Response()
    response.error.value = 0
    response.data.value = list(chunk)
    return response

def offline_check(image):
    reconstructed = bytearray()

    for offset in range(0, len(image), 256):
        chunk = image[offset:offset + 256]
        response = read_response(chunk)
        reconstructed.extend(bytes(response.data.value))

    if bytes(reconstructed) != image:
        raise RuntimeError("File server reconstruction failed")

    if len(read_response(b"").data.value) != 0:
        raise RuntimeError("EOF response failed")

    print("IMAGE SIZE:", len(image))
    print("SHA256:", EXPECTED_SHA)
    print("FINGERPRINT:", hex(EXPECTED_CRC))
    print("DATA BLOCKS:", len(image) // 256)
    print("DESCRIPTOR: OK")
    print("FILE SERVER RESPONSE TEST: OK")
    print("EOF RESPONSE TEST: OK")
    print("OFFLINE VALIDATION: SUCCESS")

async def flash(image, cold):
    loop = asyncio.get_running_loop()

    transport = CANTransport(
        SocketCANMedia("can0", 64, disable_brs=True),
        local_node_id=HOST
    )

    node = pycyphal.application.make_node(
        GetInfo_1.Response(name="phoenix.anfc.flasher"),
        transport=transport
    )

    hb = node.make_subscriber(Heartbeat_1)
    pnp = node.make_subscriber(NodeIDAllocationData_2)
    pub = node.make_publisher(NodeIDAllocationData_2)
    info = node.make_client(GetInfo_1, TARGET)
    cmd = node.make_client(ExecuteCommand_1_3, TARGET)
    server = node.get_server(Read_1_1)

    armed = False
    last_activity = loop.time()
    last_heartbeat = 0.0
    latest = None
    blocks = set()

    cold_contact = asyncio.Event()
    read_seen = asyncio.Event()
    eof = asyncio.Event()
    app_started = asyncio.Event()

    tasks = []

    async def allocator():
        while True:
            item = await pnp.receive_for(1.0)

            if item is None:
                continue

            msg, meta = item

            if meta.source_node_id is not None:
                continue

            if bytes(msg.unique_id).hex() != UID:
                continue

            success = await pub.publish(
                NodeIDAllocationData_2(
                    node_id=ID_1(TARGET),
                    unique_id=msg.unique_id
                )
            )

            if success:
                print("PNP:", msg.node_id.value, flush=True)

                if msg.node_id.value == 65535:
                    cold_contact.set()

    async def monitor():
        nonlocal latest, last_heartbeat

        while True:
            item = await hb.receive_for(1.0)

            if item is None:
                continue

            msg, meta = item

            if meta.source_node_id != TARGET:
                continue

            latest = msg
            last_heartbeat = loop.time()

            if (
                eof.is_set()
                and msg.mode.value == 1
                and msg.health.value == 0
            ):
                app_started.set()

    async def serve_read(request, metadata):
        nonlocal last_activity

        if not armed or metadata.client_node_id != TARGET:
            return None

        offset = int(request.offset)
        path = bytes(request.path.path)

        if (
            path != REMOTE_PATH
            or not 0 <= offset <= len(image)
            or offset % 256 != 0
        ):
            print("INVALID READ REQUEST:", path, offset)
            return None

        read_seen.set()
        last_activity = loop.time()
        chunk = image[offset:offset + 256]

        if chunk:
            previous = len(blocks)
            blocks.add(offset)

            if len(blocks) != previous:
                total = len(blocks) * 256

                if len(blocks) % 32 == 0 or total == len(image):
                    print(
                        f"TRANSFER: {total}/{len(image)} "
                        f"({100 * total / len(image):.1f}%)",
                        flush=True
                    )

        elif offset == len(image):
            if len(blocks) != len(image) // 256:
                print("EOF WITH MISSING BLOCKS")
                return None

            eof.set()
            print("EOF REQUESTED", flush=True)

        return read_response(chunk)

    async def identify(attempts, timeout):
        info.response_timeout = timeout

        for _ in range(attempts):
            remote = await info(GetInfo_1.Request())

            if remote is None:
                continue

            if bytes(remote.unique_id).hex() != UID:
                raise RuntimeError("UID mismatch")

            if bytes(remote.name).decode() != NAME:
                raise RuntimeError("Device name mismatch")

            return remote

        raise RuntimeError("GetInfo timeout")

    def bootloader_ready():
        return (
            latest is not None
            and loop.time() - last_heartbeat < 2.5
            and latest.mode.value == 3
            and latest.health.value in (1, 3)
        )

    try:
        tasks = [
            asyncio.create_task(allocator()),
            asyncio.create_task(monitor())
        ]

        server.serve_in_background(serve_read)

        if cold:
            print("READY - POWER ON ANFC", flush=True)
            await asyncio.wait_for(cold_contact.wait(), 30)
            remote = await identify(1, 0.25)
        else:
            node.start()
            await asyncio.sleep(2)

            if not bootloader_ready():
                raise RuntimeError("Bootloader not ready")

            remote = await identify(5, 3)

        if (
            remote.software_version.major != 0
            or remote.software_version.minor != 0
            or remote.hardware_version.major != 51
            or remote.hardware_version.minor != 17
        ):
            raise RuntimeError("Bootloader identity mismatch")

        print("BOOTLOADER VERIFIED", flush=True)

        if not cold:
            if list(remote.software_image_crc) != [EXPECTED_CRC]:
                raise RuntimeError("Unexpected installed fingerprint")

        armed = True
        last_activity = loop.time()
        cmd.response_timeout = 0.25 if cold else 3.0

        for attempt in range(3):
            if read_seen.is_set():
                break

            if attempt > 0 and not bootloader_ready():
                break

            print(f"UPDATE REQUEST {attempt+1}", flush=True)

            result = await cmd(
                ExecuteCommand_1_3.Request(
                    command=65533,
                    parameter=REMOTE_PATH
                )
            )

            print("UPDATE RESPONSE:", result, flush=True)

            if read_seen.is_set():
                break

            if result is not None:
                if result.status != 0:
                    raise RuntimeError("Update rejected")
                break

            await asyncio.sleep(1)

        if cold:
            node.start()

        while not eof.is_set():
            await asyncio.sleep(0.2)

            if loop.time() - last_activity > 30:
                raise RuntimeError("Firmware transfer stalled")

        print("ALL BLOCKS REQUESTED", flush=True)
        print("WAITING FOR APPLICATION", flush=True)

        await asyncio.wait_for(app_started.wait(), 60)

        armed = False
        await identify(5, 3)

        salt = secrets.token_bytes(4)
        expected = hashlib.sha256(salt + image).digest()

        cmd.response_timeout = 15.0

        for _ in range(3):
            result = await cmd(
                ExecuteCommand_1_3.Request(
                    command=1,
                    parameter=salt
                )
            )

            if result is not None:
                break
        else:
            raise RuntimeError("Post-update hash timeout")

        if result.status != 0:
            raise RuntimeError("Post-update hash rejected")

        if bytes(result.output) != expected:
            raise RuntimeError("Post-update firmware mismatch")

        print("APPLICATION STARTED")
        print("FULL SHA256 MATCH: True")
        print("ORIGINAL FIRMWARE VERIFIED")

    finally:
        armed = False

        for task in tasks:
            task.cancel()

        await asyncio.gather(*tasks, return_exceptions=True)

        info.close()
        cmd.close()
        hb.close()
        pnp.close()
        pub.close()
        node.close()

def main():
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group()

    modes.add_argument("--flash-original", action="store_true")
    modes.add_argument("--recover-cold", action="store_true")

    args = parser.parse_args()
    image = load_image()

    offline_check(image)

    if args.flash_original or args.recover_cold:
        asyncio.run(flash(image, args.recover_cold))
    else:
        print("OFFLINE MODE - NO CAN ACCESS - NO FLASH")

if __name__ == "__main__":
    main()
