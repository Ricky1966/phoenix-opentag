"""Continuous Prusa ANFC OpenPrintTag reader."""

import asyncio
import json
from collections import deque

import flash_anfc as f
import pycyphal.dsdl
import uavcan.node
import uavcan.pnp
import prusa3d.nfc.command as cmd
import prusa3d.nfc.event as evt

from tag_decoder import decode_tag, TagDecodeError


async def main():
    media = f.SocketCANMedia("can0", 64, disable_brs=True)
    transport = f.CANTransport(media, local_node_id=1)
    info = f.GetInfo_1.Response(name="phoenix.nfc.test")
    node = f.pycyphal.application.make_node(
        info, transport=transport
    )

    sub = node.make_subscriber(uavcan.pnp.NodeIDAllocationData_2)
    pub = node.make_publisher(uavcan.pnp.NodeIDAllocationData_2)
    client = node.make_client(cmd.Request_1_0, 2, 101)
    ack = node.make_client(cmd.AcceptEvent_1, 2, 100)
    events = node.make_subscriber(evt.Event_1, 1000)

    counter = 30
    deferred = deque()

    async def send(kind, data):
        nonlocal counter
        counter = counter % 255 + 1
        request = cmd.Request_1_0.Request()

        pycyphal.dsdl.update_from_builtin(request, {
            "request_id": counter,
            "request": {kind: data}
        })

        result = None

        for _ in range(5):
            result = await client(request)
            if result is not None:
                break

        if result is None or result.status != 0:
            raise RuntimeError(f"Comando non accettato: {kind}")

        return counter

    async def get_event(timeout=1):
        event = await events.get(timeout=timeout)

        if event is None:
            return None

        data = pycyphal.dsdl.to_builtin(event)["data"]

        await ack(cmd.AcceptEvent_1.Request(
            event_id=event.event_id
        ))

        return data

    async def wait_result(request_id, current=None):
        deadline = asyncio.get_running_loop().time() + 10

        while asyncio.get_running_loop().time() < deadline:
            data = await get_event()

            if data is None:
                continue

            if current is not None:
                tag, uid = current

                if "tag_lost" in data:
                    deferred.append(data)

                    if data["tag_lost"]["tag"]["value"] == tag:
                        raise RuntimeError(
                            "Bobina rimossa durante la lettura"
                        )

                if "tag_detected" in data:
                    detected = data["tag_detected"]
                    identity = (
                        detected["tag"]["value"],
                        bytes(detected["uid"])
                    )

                    if identity != current:
                        deferred.append(data)
                        raise RuntimeError(
                            "Bobina cambiata durante la lettura"
                        )

            done = data.get("request_done", {})

            if done.get("request_id", {}).get("value") == request_id:
                return done.get("result", {})

        raise RuntimeError("Timeout risposta NFC")

    async def execute(kind, data=None):
        request_id = await send(kind, data or {})
        return await wait_result(request_id)

    async def read_raw(current, offset, size):
        request_id = await send("raw_read", {
            "tag": current[0],
            "offset": offset,
            "num_bytes": size
        })

        result = await wait_result(request_id, current)
        raw = result.get("raw_read", {})

        if "data" not in raw:
            raise RuntimeError(f"Errore RAW: {raw}")

        payload = bytes(raw["data"])

        if len(payload) != size:
            raise RuntimeError("Lunghezza RAW errata")

        return payload

    async def read_full(current):
        memory = bytearray(await read_raw(current, 0, 64))

        if memory[0] != 0xE1 or memory[4] != 0x03:
            raise RuntimeError("Formato NFC non supportato")

        if memory[5] == 0xFF:
            length = int.from_bytes(memory[6:8], "big")
            offset = 8
        else:
            length = memory[5]
            offset = 6

        total = offset + length

        if not 0 < length or total > 4096:
            raise RuntimeError("Lunghezza NDEF non valida")

        while len(memory) < total:
            position = len(memory)
            size = min(64, total - position)

            memory.extend(
                await read_raw(current, position, size)
            )

        return bytes(memory[:total])

    try:
        node.start()

        msg = await sub.get(timeout=3)

        if msg is not None:
            assert bytes(msg.unique_id).hex() == f.UID

            await pub.publish(uavcan.pnp.NodeIDAllocationData_2(
                node_id=uavcan.node.ID_1(2),
                unique_id=msg.unique_id
            ))

            print("NODE ID ASSEGNATO", flush=True)
            await asyncio.sleep(2)

        await execute("disable_radio")
        await asyncio.sleep(2)

        await execute("set_config", {
            "auto_forget_tag": [True]
        })

        await execute("enable_radio")
        await execute("reset_state")

        print("ANTENNA PRONTA", flush=True)
        print("AVVICINA LA BOBINA", flush=True)
        print("CTRL+C = USCITA", flush=True)

        active = None

        while True:
            data = deferred.popleft() if deferred else await get_event()

            if data is None:
                continue

            if "tag_lost" in data:
                tag = data["tag_lost"]["tag"]["value"]

                if active is not None and active[0] == tag:
                    active = None
                    print("BOBINA RIMOSSA", flush=True)

            if "tag_detected" not in data:
                continue

            detected = data["tag_detected"]

            current = (
                detected["tag"]["value"],
                bytes(detected["uid"])
            )

            if current == active:
                continue

            active = current

            uid = current[1][::-1].hex().upper()

            print("\nBOBINA RILEVATA:", uid, flush=True)

            try:
                raw = await read_full(current)

                print("BYTE LETTI:", len(raw), flush=True)

                event = decode_tag(
                    raw,
                    uid,
                    reader_id="prusa-anfc-test",
                    firmware="test"
                )

                print(json.dumps(
                    event, indent=4, ensure_ascii=False
                ), flush=True)

                print("DECODIFICA RIUSCITA", flush=True)

            except (RuntimeError, TagDecodeError) as error:
                print("ERRORE:", error, flush=True)

    finally:
        node.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nLETTORE TERMINATO")
