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
    commands = asyncio.Queue()
    pending_reads = set()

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

        print(kind, result, flush=True)

        if result is None or result.status != 0:
            raise RuntimeError("Comando non accettato")

        return counter

    async def get_event(timeout=1):
        event = await events.get(timeout=timeout)
        if event is None:
            return None

        data = pycyphal.dsdl.to_builtin(event)["data"]
        print("EVENTO:", data, flush=True)

        await ack(cmd.AcceptEvent_1.Request(
            event_id=event.event_id))

        return data

    async def wait_result(request_id):
        deadline = asyncio.get_running_loop().time() + 10

        while asyncio.get_running_loop().time() < deadline:
            data = await get_event()
            if data is None:
                continue

            done = data.get("request_done", {})
            if done.get("request_id", {}).get("value") == request_id:
                return done.get("result", {})

        raise RuntimeError("Timeout risposta NFC")

    async def execute(kind, data=None):
        request_id = await send(kind, data or {})
        return await wait_result(request_id)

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

        print("\n===== CONFIGURAZIONE AUTO FORGET =====",
              flush=True)

        print(await execute("set_config", {
            "auto_forget_tag": [True]
        }), flush=True)

        await execute("enable_radio")

        print("\n===== RESET INIZIALE =====", flush=True)
        print(await execute("reset_state"), flush=True)

        loop = asyncio.get_running_loop()

        with open("/dev/tty", "r") as tty:

            def keyboard():
                line = tty.readline()
                commands.put_nowait(line.strip().lower())

            loop.add_reader(tty.fileno(), keyboard)

            print("\nAVVICINA ORA LA BOBINA", flush=True)
            print("R + INVIO = RESET LETTORE", flush=True)
            print("Q + INVIO = USCITA", flush=True)

            try:
                while True:
                    if not commands.empty():
                        command = await commands.get()

                        if command == "q":
                            break

                        if command == "r":
                            print("\n===== RESET LETTORE =====",
                                  flush=True)
                            await send("reset_state", {})

                    data = await get_event(timeout=0.5)

                    if data is None:
                        continue

                    if "tag_detected" in data:
                        detected = data["tag_detected"]
                        tag = detected["tag"]["value"]
                        uid = bytes(detected["uid"])

                        print("UID:", uid.hex(" ").upper(),
                              flush=True)

                        request_id = await send("raw_read", {
                            "tag": tag,
                            "offset": 0,
                            "num_bytes": 64
                        })

                        pending_reads.add(request_id)

                    if "tag_lost" in data:
                        print("BOBINA RIMOSSA", flush=True)

                    done = data.get("request_done", {})
                    rid = done.get("request_id", {}).get("value")

                    if rid in pending_reads:
                        pending_reads.remove(rid)
                        raw = done.get("result", {}).get("raw_read", {})

                        if "data" in raw:
                            payload = bytes(raw["data"])
                            print("HEX:", payload.hex(" ").upper(),
                                  flush=True)
                            print("LETTURA RIUSCITA", flush=True)
                        else:
                            print("ERRORE LETTURA:", raw, flush=True)

            finally:
                loop.remove_reader(tty.fileno())

    finally:
        node.close()

asyncio.run(main())
