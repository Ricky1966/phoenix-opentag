import asyncio
import flash_anfc as f
import pycyphal.dsdl
import uavcan.node
import uavcan.pnp
import prusa3d.nfc.command as cmd
import prusa3d.nfc.event as evt

async def main():
    media = f.SocketCANMedia("can0", 64, disable_brs=True)
    transport = f.CANTransport(media, local_node_id=1)
    info = f.GetInfo_1.Response(name="phoenix.nfc.test")
    node = f.pycyphal.application.make_node(info, transport=transport)

    sub = node.make_subscriber(uavcan.pnp.NodeIDAllocationData_2)
    pub = node.make_publisher(uavcan.pnp.NodeIDAllocationData_2)
    client = node.make_client(cmd.Request_1_0, 2, 101)
    ack = node.make_client(cmd.AcceptEvent_1, 2, 100)
    events = node.make_subscriber(evt.Event_1, 1000)

    counter = 30

    async def send(kind, data):
        nonlocal counter
        counter += 1
        request = cmd.Request_1_0.Request()

        pycyphal.dsdl.update_from_builtin(request, {
            "request_id": counter,
            "request": {kind: data}
        })

        result = None
        for i in range(5):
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
            event_id=event.event_id))

        return data

    async def wait_result(request_id, tag=None):
        deadline = asyncio.get_running_loop().time() + 10

        while asyncio.get_running_loop().time() < deadline:
            data = await get_event()

            if data is None:
                continue

            if tag is not None and "tag_lost" in data:
                if data["tag_lost"]["tag"]["value"] == tag:
                    raise RuntimeError("Bobina rimossa durante la lettura")

            done = data.get("request_done", {})

            if done.get("request_id", {}).get("value") == request_id:
                return done.get("result", {})

        raise RuntimeError("Timeout risposta NFC")

    async def execute(kind, data=None):
        request_id = await send(kind, data or {})
        return await wait_result(request_id)

    async def read_raw(tag, offset, size):
        print(f"LETTURA: offset={offset}, byte={size}", flush=True)

        request_id = await send("raw_read", {
            "tag": tag,
            "offset": offset,
            "num_bytes": size
        })

        result = await wait_result(request_id, tag)
        raw = result.get("raw_read", {})

        if "data" not in raw:
            raise RuntimeError(f"Errore lettura: {raw}")

        payload = bytes(raw["data"])

        if len(payload) != size:
            raise RuntimeError("Lunghezza risposta errata")

        print("OK:", payload.hex(" ").upper(), flush=True)

        return payload

    try:
        node.start()

        msg = await sub.get(timeout=3)
        if msg is not None:
            assert bytes(msg.unique_id).hex() == f.UID

            await pub.publish(uavcan.pnp.NodeIDAllocationData_2(
                node_id=uavcan.node.ID_1(2),
                unique_id=msg.unique_id))

            print("NODE ID ASSEGNATO", flush=True)
            await asyncio.sleep(2)

        await execute("disable_radio")
        await asyncio.sleep(2)

        await execute("set_config", {
            "auto_forget_tag": [True]
        })

        await execute("enable_radio")
        await execute("reset_state")

        print("\nANTENNA PRONTA", flush=True)
        print("AVVICINA ORA LA BOBINA", flush=True)

        tag = None
        deadline = asyncio.get_running_loop().time() + 60

        while asyncio.get_running_loop().time() < deadline:
            data = await get_event()

            if data and "tag_detected" in data:
                detected = data["tag_detected"]
                tag = detected["tag"]["value"]
                uid = bytes(detected["uid"])

                print("UID:", uid.hex(" ").upper(), flush=True)
                break

        if tag is None:
            print("NESSUN TAG RILEVATO", flush=True)
            return

        print("\n===== LETTURA COMPLETA =====", flush=True)

        memory = bytearray(await read_raw(tag, 0, 64))

        if memory[0] != 0xE1 or memory[4] != 0x03:
            raise RuntimeError("Intestazione NFC non prevista")

        if memory[5] == 0xFF:
            ndef_length = int.from_bytes(memory[6:8], "big")
            ndef_offset = 8
        else:
            ndef_length = memory[5]
            ndef_offset = 6

        total = ndef_offset + ndef_length

        print("LUNGHEZZA NDEF:", ndef_length, flush=True)
        print("BYTE TOTALI DA LEGGERE:", total, flush=True)

        while len(memory) < total:
            offset = len(memory)
            size = min(64, total - offset)
            memory.extend(await read_raw(tag, offset, size))

        memory = memory[:total]
        ndef = bytes(memory[ndef_offset:])

        print("\n===== RISULTATO FINALE =====", flush=True)
        print("UID:", uid.hex(" ").upper())
        print("BYTE LETTI:", len(memory))
        print("NDEF:", len(ndef), "byte")

        print("\n===== DUMP ESADECIMALE =====")

        for offset in range(0, len(memory), 16):
            chunk = memory[offset:offset + 16]
            hexdump = chunk.hex(" ").upper()
            ascii_dump = "".join(
                chr(b) if 32 <= b < 127 else "."
                for b in chunk
            )
            print(f"{offset:04X}  {hexdump:<47}  {ascii_dump}")

        print("\n===== DATI RAW COMPLETI =====")
        print(memory.hex().upper())

        print("\nLETTURA COMPLETA RIUSCITA", flush=True)

    finally:
        node.close()

asyncio.run(main())
