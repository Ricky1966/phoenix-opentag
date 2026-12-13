import asyncio
import time

import pycyphal.application
from pycyphal.transport.can import CANTransport
from pycyphal.transport.can.media.socketcan import SocketCANMedia

import uavcan.node
import uavcan.pnp

import os
import re
UID = os.environ.get("ANFC_UID", "").lower()
if not re.fullmatch(r"[0-9a-f]{32}", UID):
    raise RuntimeError("Set ANFC_UID to the verified device UID")

async def main():
    media = SocketCANMedia("can0", 64, disable_brs=True)
    transport = CANTransport(media, local_node_id=1)
    info = uavcan.node.GetInfo_1.Response(
        name="phoenix.anfc.diagnostic"
    )
    node = pycyphal.application.make_node(
        info, transport=transport
    )

    pnp = node.make_subscriber(uavcan.pnp.NodeIDAllocationData_2)
    pub = node.make_publisher(uavcan.pnp.NodeIDAllocationData_2)
    heartbeat = node.make_subscriber(uavcan.node.Heartbeat_1)

    start = time.monotonic()

    def log(message):
        print(f"{time.monotonic()-start:8.3f}s | {message}", flush=True)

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

            log(f"PnP: Node ID richiesto={msg.node_id.value}")

            result = await pub.publish(
                uavcan.pnp.NodeIDAllocationData_2(
                    node_id=uavcan.node.ID_1(2),
                    unique_id=msg.unique_id
                )
            )

            log(f"Assegnazione Node ID 2: {result}")

    async def monitor():
        while True:
            item = await heartbeat.receive_for(1.0)
            if item is None:
                continue

            msg, meta = item

            if meta.source_node_id != 2:
                continue

            log(
                f"HEARTBEAT node=2 "
                f"uptime={msg.uptime} "
                f"health={msg.health.value} "
                f"mode={msg.mode.value} "
                f"vssc={msg.vendor_specific_status_code}"
            )


    async def restart_once():
        await asyncio.sleep(2)

        client = node.make_client(uavcan.node.GetInfo_1, 2)
        client.response_timeout = 2.0
        remote = await client(uavcan.node.GetInfo_1.Request())

        if remote is None:
            log("GetInfo timeout - restart cancelled")
            return

        if bytes(remote.unique_id).hex() != UID:
            log("UID mismatch - restart cancelled")
            return

        if bytes(remote.name).decode() != "cz.prusa3d.honeybee.nfc":
            log("Device name mismatch - restart cancelled")
            return

        log("DEVICE VERIFIED")
        log("SENDING SOFTWARE RESTART")

        command = node.make_client(
            uavcan.node.ExecuteCommand_1_3, 2
        )
        command.response_timeout = 1.0

        result = await command(
            uavcan.node.ExecuteCommand_1_3.Request(
                command=65535
            )
        )

        log(f"Restart response: {result}")

    try:
        node.start()
        log("MONITOR PRONTO - RIACCENDERE ANTENNA")
        await asyncio.gather(allocator(), monitor(), restart_once())
    finally:
        node.close()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
