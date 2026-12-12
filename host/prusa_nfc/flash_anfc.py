import asyncio
import hashlib
import sys
from pathlib import Path

import pycyphal.application
from pycyphal.transport.can import CANTransport
from pycyphal.transport.can.media.socketcan import SocketCANMedia
from uavcan.node import GetInfo_1, ExecuteCommand_1_3
from uavcan.file import Read_1_1

HOST = 1
TARGET = 2
UID = "73006500065042584335332000000000"
NAME = "cz.prusa3d.honeybee.nfc"
SHA256 = "1f00fff1608d28ec1835e871a7d692721fc2a16ce0f39ae3b7b424568e748ab1"
REMOTE_PATH = b"/path/to/fw"

async def main():
    media = SocketCANMedia("can0", 64, disable_brs=True)
    transport = CANTransport(media, local_node_id=HOST)
    info = GetInfo_1.Response(name="phoenix.nfc.test")
    node = pycyphal.application.make_node(info, transport=transport)

    armed = False
    eof = asyncio.Event()
    last_activity = asyncio.get_running_loop().time()
    high_water = 0

    async def serve_read(request, metadata):
        nonlocal last_activity, high_water

        if not armed or metadata.client_node_id != TARGET:
            return None

        offset = int(request.offset)
        path = bytes(request.path.path)

        if path != REMOTE_PATH or not 0 <= offset <= len(image):
            print("Richiesta non valida:", path, offset, flush=True)
            return None

        chunk = image[offset:offset + 256]
        last_activity = asyncio.get_running_loop().time()
        end = offset + len(chunk)

        if end > high_water:
            high_water = end
            print(f"\rTrasferimento: {end}/{len(image)} "
                  f"({100 * end / len(image):.1f}%)",
                  end="", flush=True)

        response = Read_1_1.Response()
        response.error.value = 0
        response.data.value = list(chunk)

        if len(chunk) < 256:
            eof.set()

        return response

    try:
        node.start()

        client = node.make_client(GetInfo_1, TARGET)
        client.response_timeout = 5
        for attempt in range(5):
            remote = await client(GetInfo_1.Request())
            print(f"GetInfo tentativo {attempt+1}:",
                  remote is not None, flush=True)
            if remote is not None:
                break

        if remote is None:
            raise RuntimeError("GetInfo senza risposta")

        if bytes(remote.unique_id).hex() != UID:
            raise RuntimeError("UID non corrispondente")

        if bytes(remote.name).decode() != NAME:
            raise RuntimeError("Dispositivo non corrispondente")

        print("Dispositivo identificato:", NAME)

        server = node.get_server(Read_1_1)
        server.serve_in_background(serve_read)

        command = node.make_client(ExecuteCommand_1_3, TARGET)
        command.response_timeout = 5

        armed = True
        last_activity = asyncio.get_running_loop().time()

        for attempt in range(5):
            result = await command(
                ExecuteCommand_1_3.Request(
                    command=65533,
                    parameter=REMOTE_PATH
                )
            )
            if result is not None or high_water > 0 or eof.is_set():
                break
            print(f"Update tentativo {attempt+1}: timeout",
                  flush=True)

        print("BEGIN SOFTWARE UPDATE:", result, flush=True)

        if result is None or result.status != 0:
            print("Comando non confermato; monitoraggio richieste CAN")

        while not eof.is_set():
            await asyncio.sleep(0.2)
            if asyncio.get_running_loop().time() - last_activity > 30:
                raise RuntimeError("Timeout trasferimento")

        print("\nFine file richiesta dal bootloader")
        await asyncio.sleep(10)
        print("Trasferimento terminato. Verificare heartbeat.")

    finally:
        node.close()

if __name__ == "__main__":
    image = Path(__file__).with_name("fw-anfc.bin").read_bytes()

    assert len(image) == 212992, "Dimensione errata"
    assert hashlib.sha256(image).hexdigest() == SHA256, "Checksum errato"

    print("Dimensione e SHA256 verificati.")
    if sys.argv[1:] == ["--flash"]:
        asyncio.run(main())
    else:
        print("Modalita offline: nessun accesso CAN.")
