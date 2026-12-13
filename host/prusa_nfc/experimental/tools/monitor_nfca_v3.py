import asyncio
import time
import sys
import pycyphal.application
from pycyphal.transport.can import CANTransport
from pycyphal.transport.can.media.socketcan import SocketCANMedia
from uavcan.node import GetInfo_1, Heartbeat_1, ID_1, ExecuteCommand_1_3
from uavcan.pnp import NodeIDAllocationData_2
from uavcan.diagnostic import Record_1

import os
import re
UID = os.environ.get("ANFC_UID", "").lower()
if not re.fullmatch(r"[0-9a-f]{32}", UID):
    raise RuntimeError("Set ANFC_UID to the verified device UID")

async def main():
    transport = CANTransport(
        SocketCANMedia("can0", 64, disable_brs=True),
        local_node_id=1
    )

    node = pycyphal.application.make_node(
        GetInfo_1.Response(name="phoenix.anfc.diagnostic"),
        transport=transport
    )

    pnp = node.make_subscriber(NodeIDAllocationData_2)
    pub = node.make_publisher(NodeIDAllocationData_2)
    hb = node.make_subscriber(Heartbeat_1)
    logs = node.make_subscriber(Record_1)

    info = node.make_client(GetInfo_1, 2)
    command = node.make_client(ExecuteCommand_1_3, 2)
    info.response_timeout = 3.0
    command.response_timeout = 3.0

    ready = asyncio.Event()
    result = asyncio.Event()
    last_heartbeat = 0.0

    start = time.monotonic()

    def log(message):
        print(f"{time.monotonic()-start:8.3f}s | {message}",
              flush=True)

    async def allocator():
        while True:
            item = await pnp.receive_for(1.0)
            if item is None:
                continue
            msg, meta = item
            if meta.source_node_id is None and bytes(msg.unique_id).hex() == UID:
                await pub.publish(NodeIDAllocationData_2(
                    node_id=ID_1(2),
                    unique_id=msg.unique_id
                ))
                log(f"PNP: {msg.node_id.value} -> 2")

    async def monitor():
        nonlocal last_heartbeat
        while True:
            item = await hb.receive_for(1.0)
            if item is None:
                continue
            msg, meta = item
            if meta.source_node_id == 2:
                last_heartbeat = time.monotonic()
                if msg.mode.value == 1 and msg.health.value == 0:
                    ready.set()
                else:
                    ready.clear()

    async def diagnostics():
        while True:
            item = await logs.receive_for(1.0)
            if item is None:
                continue
            msg, meta = item
            if meta.source_node_id == 2:
                text = bytes(msg.text).decode(errors="replace")
                log("DIAGNOSTIC: " + text)
                if "NFC-A antenna " in text:
                    result.set()

    async def wait_enter():
        loop = asyncio.get_running_loop()
        future = loop.create_future()

        def input_ready():
            if not future.done():
                future.set_result(sys.stdin.readline())

        loop.add_reader(sys.stdin.fileno(), input_ready)
        try:
            return await future
        finally:
            loop.remove_reader(sys.stdin.fileno())

    async def scan():
        if not ready.is_set() or time.monotonic() - last_heartbeat > 3:
            log("ERRORE: antenna non operativa")
            return False

        result.clear()
        log("NFC-A: invio REQA")

        response = await command(
            ExecuteCommand_1_3.Request(command=0x504E)
        )

        if response is None:
            log("ERRORE: nessuna risposta CAN")
            return False

        if response.status != 0:
            log(f"ERRORE: comando rifiutato, status={response.status}")
            return False

        log("Richiesta accodata")

        try:
            await asyncio.wait_for(result.wait(), timeout=10)
        except asyncio.TimeoutError:
            log("ERRORE: risultato diagnostico non ricevuto")
            return False

        return True

    async def interactive():
        log("RICERCA ANTENNA")

        try:
            await asyncio.wait_for(ready.wait(), timeout=20)
        except asyncio.TimeoutError:
            log("ERRORE: antenna non rilevata")
            return

        node.start()

        remote = None
        for _ in range(3):
            remote = await info(GetInfo_1.Request())
            if remote is not None:
                break

        if remote is None:
            log("ERRORE: GetInfo timeout")
            return

        if (bytes(remote.unique_id).hex() != UID
                or bytes(remote.name).decode() != "cz.prusa3d.honeybee.nfc"):
            log("ERRORE: identita antenna non corrispondente")
            return

        log("ANTENNA VERIFICATA")
        log("PHOENIX NFC-A DIAGNOSTIC V3")

        while True:
            if not await scan():
                return

            print("\nINVIO = NUOVO TEST | CTRL+C = USCITA", flush=True)

            if not await wait_enter():
                return

    tasks = [
        asyncio.create_task(allocator()),
        asyncio.create_task(monitor()),
        asyncio.create_task(diagnostics())
    ]

    try:
        await interactive()
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        command.close()
        info.close()
        logs.close()
        hb.close()
        pnp.close()
        pub.close()
        node.close()

try:
    asyncio.run(main())
except KeyboardInterrupt:
    print("MONITOR TERMINATO")
