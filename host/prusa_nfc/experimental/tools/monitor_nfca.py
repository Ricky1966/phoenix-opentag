import asyncio
import time
import pycyphal.application
from pycyphal.transport.can import CANTransport
from pycyphal.transport.can.media.socketcan import SocketCANMedia
from uavcan.node import GetInfo_1, Heartbeat_1, ID_1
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
        while True:
            item = await hb.receive_for(1.0)
            if item is None:
                continue
            msg, meta = item
            if meta.source_node_id == 2:
                log(f"HEARTBEAT uptime={msg.uptime} "
                    f"health={msg.health.value} "
                    f"mode={msg.mode.value}")

    async def diagnostics():
        while True:
            item = await logs.receive_for(1.0)
            if item is None:
                continue
            msg, meta = item
            if meta.source_node_id == 2:
                log("DIAGNOSTIC: " +
                    bytes(msg.text).decode(errors="replace"))

    tasks = [
        asyncio.create_task(allocator()),
        asyncio.create_task(monitor()),
        asyncio.create_task(diagnostics())
    ]

    try:
        log("PRONTO - ACCENDERE ANTENNA")
        await asyncio.gather(*tasks)
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        logs.close()
        hb.close()
        pnp.close()
        pub.close()
        node.close()

try:
    asyncio.run(main())
except KeyboardInterrupt:
    print("MONITOR TERMINATO")
