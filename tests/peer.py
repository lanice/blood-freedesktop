"""Independent peers. Run via scripts/private."""

import asyncio
import os
import sys
from pathlib import Path

from dbus_fast import Message, MessageType
from dbus_fast.aio import MessageBus


def isolated():
    home = Path.home()
    address = os.environ["DBUS_SESSION_BUS_ADDRESS"]
    if not (
        home.parent == Path("/tmp")
        and home.name.startswith("blood-bus.")
        and os.environ["XDG_RUNTIME_DIR"] == str(home)
        and address.startswith(f"unix:path={home}/bus,guid=")
        and ";" not in address
        and (home / "bus").is_socket()
    ):
        raise RuntimeError("private bus required")
    return address


async def run(binary, *args, expected=0):
    isolated()
    p = await asyncio.create_subprocess_exec(binary, *args)
    try:
        result = await asyncio.wait_for(p.wait(), 6)
        assert result == expected, (binary, args, result)
    finally:
        if p.returncode is None:
            p.kill()
            await p.wait()


async def stack(binary):
    bus = await MessageBus(bus_address=isolated()).connect()
    name = "org.example.BloodTest"
    await bus.request_name(name)
    calls = []

    def handle(m):
        if m.message_type != MessageType.METHOD_CALL or m.interface != name:
            return False
        calls.append(m.member)
        if m.member == "Echo":
            bus.send(Message.new_signal("/test", name, "Done", "s", ["first"]))
            return Message.new_method_return(m, "s", ["live"])
        if m.member == "Reject":
            return Message.new_error(m, "org.freedesktop.DBus.Error.Failed", "fixture")
        if m.member == "Release":
            asyncio.create_task(bus.release_name(name))
            return Message.new_method_return(m)
        return True

    bus.add_message_handler(handle)
    await run(binary)
    assert calls == ["Echo", "Reject", "Release", "Stall"]
    bus.disconnect()
    print("dbus.io private call, signal, error, owner loss and interrupted wait passed")


if __name__ == "__main__":
    asyncio.run(stack(sys.argv[1]))
