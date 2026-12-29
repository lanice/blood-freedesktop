"""Exercise a private daemon, including a stream that stops taking writes."""

import asyncio
import os
import resource
import sys
from contextlib import suppress
from pathlib import Path

from dbus_fast import Message, MessageType
from dbus_fast.aio import MessageBus
from peer import isolated, run


async def stalled(binary, socket, mode, handler):
    path = Path.home() / socket
    done = asyncio.get_running_loop().create_future()
    exited = asyncio.Event()

    async def accept(reader, writer):
        try:
            await handler(reader, writer, exited)
            done.set_result(None)
        except (AssertionError, OSError) as error:
            done.set_exception(error)
        finally:
            writer.close()

    async with await asyncio.start_unix_server(accept, path, limit=4096):
        proc = await asyncio.create_subprocess_exec(
            binary,
            env={
                **os.environ,
                "MODE": mode,
                "DBUS_SESSION_BUS_ADDRESS": f"unix:path={path}",
            },
        )
        try:
            result = await asyncio.wait_for(proc.wait(), 3)
        finally:
            if proc.returncode is None:
                proc.kill()
                await proc.wait()
            exited.set()
        await asyncio.wait_for(done, 2)
        assert result == 0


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
    old = bus.unique_name
    bus.disconnect()
    bus = await MessageBus(bus_address=address).connect()
    assert bus.unique_name != old
    await bus.request_name(name)
    bus.add_message_handler(handle)

    # More operations in one process than there are descriptors available.
    limits = resource.getrlimit(resource.RLIMIT_NOFILE)
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, limits[1]))
    try:
        os.environ["MODE"] = "Repeat"
        await run(binary)
        assert calls == ["Echo"] * 96
    finally:
        resource.setrlimit(resource.RLIMIT_NOFILE, limits)

    async def hang(reader, writer, exited):
        assert await reader.read(256)
        assert not await reader.read()

    await stalled(binary, "silent", "Cancel", hang)

    async def blocked(reader, writer, exited):
        # Relay authentication, Hello and the owner's name. Withhold reads
        # during the large call so the sender cannot complete its frame.
        upstream, send = await asyncio.open_unix_connection(Path.home() / "bus")

        async def forward():
            while data := await reader.read(4096):
                send.write(data)
                await send.drain()

        relay = asyncio.create_task(forward())
        try:
            history = b""
            while bus.unique_name.encode() not in history:
                chunk = await upstream.read(4096)
                assert chunk
                history += chunk
                if bus.unique_name.encode() in history:
                    relay.cancel()
                    with suppress(asyncio.CancelledError):
                        await relay
                writer.write(chunk)
            await exited.wait()
            part = await reader.read()
            assert b"Blocked" in part and len(part) < 4194304
            assert b"Dismiss" not in part
        finally:
            relay.cancel()
            send.close()

    await stalled(binary, "blocked", "Blocked", blocked)
    bus.disconnect()
    print(
        "bounded auth, method and write waits, owner restart and 96 connections passed"
    )


asyncio.run(main(sys.argv[1]))
