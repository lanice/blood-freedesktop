import asyncio
import os
import sys
from pathlib import Path

from dbus_fast import Message, MessageType
from dbus_fast.aio import MessageBus
from peer import isolated, run


async def main(binary):
    address = isolated()
    name = "org.example.BloodTest"
    bus = await MessageBus(bus_address=address).connect()
    await bus.request_name(name)
    calls = []

    def handle(m):
        if m.message_type != MessageType.METHOD_CALL or m.interface != name:
            return False
        calls.append(m.member)
        if m.member == "Echo":
            return Message.new_method_return(m)
        if m.member == "Release":
            asyncio.create_task(bus.release_name(name))
        return True

    bus.add_message_handler(handle)
    for mode in ("Cancel", "Timeout", "Echo", "Release"):
        os.environ["MODE"] = mode
        await run(binary)
        assert calls.pop() == mode
    bus.disconnect()
    # Even authentication must be interruptible.
    path = Path.home() / "silent"
    done = asyncio.Event()

    async def hang(reader, writer):
        assert await reader.read(256)
        assert not await reader.read()
        writer.close()
        done.set()

    async with await asyncio.start_unix_server(hang, path):
        proc = await asyncio.create_subprocess_exec(
            binary,
            env={
                **os.environ,
                "MODE": "Cancel",
                "DBUS_SESSION_BUS_ADDRESS": f"unix:path={path}",
            },
        )
        assert await asyncio.wait_for(proc.wait(), 3) == 0
        await asyncio.wait_for(done.wait(), 1)
    print("bounded session waits, service loss and silent authentication passed")


asyncio.run(main(sys.argv[1]))
