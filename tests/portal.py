import asyncio
import os
import re
import sys

from dbus_fast import Message, MessageType, Variant
from dbus_fast.aio import MessageBus
from peer import isolated, run

NAME = "org.freedesktop.portal.Desktop"
DESKTOP = "/org/freedesktop/portal/desktop"
CHOOSER = "org.freedesktop.portal.FileChooser"
REQUEST = "org.freedesktop.portal.Request"


def response(path, uris, status=0):
    return Message.new_signal(
        path, REQUEST, "Response", "ua{sv}", [status, {"uris": Variant("as", uris)}]
    )


async def main(binary, example):
    bus = await MessageBus(bus_address=isolated()).connect()
    other = await MessageBus(bus_address=isolated()).connect()
    os.environ["MODE"] = "absent"
    await run(binary)
    await bus.request_name(NAME)
    calls = []
    closed = asyncio.Event()
    expected = ""
    tokens = set()
    errors = []

    def handle(m):
        nonlocal expected
        if m.message_type != MessageType.METHOD_CALL:
            return False
        if m.interface == "org.freedesktop.DBus.Properties" and m.member == "Get":
            assert m.body == [CHOOSER, "version"]
            return Message.new_method_return(
                m, "v", [Variant("u", 2 if mode == "old" else 4)]
            )
        if m.interface == REQUEST and m.member == "Close":
            assert m.path == expected
            closed.set()
            # A late result should be inert, even if delivered on the next connection.
            bus.send(response(expected, ["file:///late"]))
            return True
        if m.member != "OpenFile":
            return False
        assert m.signature == "ssa{sv}" and m.interface == CHOOSER and m.path == DESKTOP
        assert m.destination == bus.unique_name
        parent, title, options = m.body
        assert options["multiple"].value is False
        if mode == "example":
            assert not parent and options["directory"].value
        else:
            assert parent == "x11:123" and title == "Select ☃"
            if mode == "folder":
                assert options["directory"].value and "filters" not in options
            else:
                assert options["filters"].signature == "a(sa(us))"
                assert options["filters"].value == [
                    ("Pictures", [(1, "image/png"), (0, "*.png")])
                ]
        token = options["handle_token"].value
        assert re.fullmatch("blood_[a-f0-9]{32}", token) and token not in tokens
        tokens.add(token)
        expected = f"{DESKTOP}/request/{m.sender[1:].replace('.', '_')}/{token}"
        if mode in ("legacy", "cancel"):
            expected += "_different"
        if mode == "flat":
            expected = f"{DESKTOP}/request/{token}"
        calls.append(mode)
        if mode == "error":
            return Message.new_error(
                m, "org.freedesktop.DBus.Error.Failed", "synthetic"
            )
        if mode == "foreign":
            foreign = f"{DESKTOP}/request/other_client/{token}"
            bus.send(response(foreign, ["file:///wrong"]))
            return Message.new_method_return(m, "o", [foreign])
        if mode == "handle":
            return Message.new_method_return(m, "o", ["/wrong"])
        if mode == "early":
            return True
        if mode == "lost":
            asyncio.create_task(bus.release_name(NAME))
        # Both an untrusted sender and a different request from the owner.
        other.send(response(expected, ["file:///impostor"]))
        bus.send(response(expected + "_wrong", ["file:///wrong"]))
        if mode in ("timeout", "cancel", "lost"):
            pass
        elif mode == "malformed":
            bus.send(Message.new_signal(expected, REQUEST, "Response", "s", ["wrong"]))
        else:
            uris = ["file:///a%20+%E2%98%83%2520"]
            if mode == "many":
                uris *= 2
            if mode == "remote":
                uris = ["file://example.org/no"]
            bus.send(
                response(
                    expected,
                    uris,
                    2 if mode == "ended" else int(mode in ("dismiss", "example")),
                )
            )
        return Message.new_method_return(m, "o", [expected])

    def observe(m):
        try:
            return handle(m)
        except Exception as e:
            errors.append(e)
            raise

    bus.add_message_handler(observe)
    for mode in [
        "old",
        "folder",
        "file",
        "legacy",
        "flat",
        "foreign",
        "dismiss",
        "ended",
        "malformed",
        "many",
        "remote",
        "error",
        "handle",
        "early",
        "cancel",
        "timeout",
        "lost",
        "file",
        "example",
    ]:
        os.environ["MODE"] = mode
        closed.clear()
        await run(
            example if mode == "example" else binary,
            expected=2 if mode == "example" else 0,
        )
        if mode != "old":
            assert calls.pop() == mode
        if mode in ("cancel", "early", "timeout", "foreign"):
            await asyncio.wait_for(closed.wait(), 1)
        if mode == "lost":
            await bus.request_name(NAME)
        assert not errors and not calls
    bus.disconnect()
    other.disconnect()
    print(
        "portal selection, races, close, timeout, dismissal, malformed data and restart passed"
    )


if __name__ == "__main__":
    asyncio.run(main(*sys.argv[1:]))
