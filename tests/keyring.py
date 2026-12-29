"""No secret material is exchanged by this peer. Real transfers run separately."""

import asyncio
import os
import sys

from dbus_fast import Message, MessageType, Variant
from dbus_fast.aio import MessageBus
from peer import isolated, run

NAME = "org.freedesktop.secrets"
ROOT = "/org/freedesktop/secrets"
PROMPT = ROOT + "/prompt/p1"
ITEM = ROOT + "/collection/test/1"
LOCKED = ROOT + "/collection/test/2"


def completed(path, result, dismissed=False):
    return Message.new_signal(
        path, "org.freedesktop.Secret.Prompt", "Completed", "bv", [dismissed, result]
    )


async def main(binary):
    bus = await MessageBus(bus_address=isolated()).connect()
    other = await MessageBus(bus_address=isolated()).connect()
    os.environ["MODE"] = "unavailable"
    await run(binary)
    await bus.request_name(NAME)
    dismissed = asyncio.Event()
    errors = []

    def handle(m):
        if m.message_type != MessageType.METHOD_CALL:
            return False
        assert m.destination == bus.unique_name
        calls.append(m.member)
        if m.member == "SearchItems":
            assert m.body == [{"fixture": "local", "purpose": "check"}]
            return Message.new_method_return(m, "aoao", [list(unlocked), list(locked)])
        if m.member == "Unlock":
            assert m.body == [[LOCKED]]
            path = "/no" if mode == "path" else PROMPT
            return Message.new_method_return(m, "aoo", [[], path])
        if m.member == "Delete":
            assert m.path in unlocked
            if mode != "remaining":
                unlocked.remove(m.path)
            return Message.new_method_return(
                m, "o", [PROMPT if mode == "delete" else "/"]
            )
        if m.member == "Dismiss":
            assert m.path == PROMPT
            dismissed.set()
            bus.send(completed(PROMPT, Variant("ao", [LOCKED])))
            return True
        if m.member == "Prompt":
            assert m.path == PROMPT and m.body == ["123"]
            other.send(completed(PROMPT, Variant("ao", [LOCKED])))
            bus.send(completed(PROMPT + "x", Variant("ao", [LOCKED])))
            if mode == "lost":
                asyncio.create_task(bus.release_name(NAME))
            elif mode not in ("cancel", "timeout"):
                result = Variant("ao", [] if mode == "denied" else [LOCKED])
                if mode == "malformed":
                    result = Variant("s", "invalid")
                if mode == "unlock":
                    locked.clear()
                    unlocked.append(LOCKED)
                bus.send(completed(PROMPT, result, mode == "dismiss"))
            return Message.new_method_return(m)
        raise AssertionError(m.member)

    def observe(m):
        try:
            return handle(m)
        except Exception as e:
            errors.append(e)
            raise

    bus.add_message_handler(observe)
    for mode in [
        "search",
        "absent",
        "locked",
        "denied",
        "path",
        "malformed",
        "dismiss",
        "cancel",
        "timeout",
        "lost",
        "delete",
        "remaining",
        "unlock",
    ]:
        os.environ["MODE"] = mode
        calls = []
        dismissed.clear()
        unlocked = [ITEM] if mode in ("search", "locked", "delete", "remaining") else []
        locked = [] if mode in ("absent", "delete", "remaining") else [LOCKED]
        await run(binary)
        if mode in ("cancel", "timeout"):
            await asyncio.wait_for(dismissed.wait(), 1)
        if mode == "lost":
            await bus.request_name(NAME)
        if mode in ("locked", "delete", "remaining", "unlock"):
            assert calls.count("Delete") == 1 and calls.count("SearchItems") == 2
        else:
            assert "Delete" not in calls
        if mode == "locked":
            assert "Unlock" not in calls
        assert not errors
    bus.disconnect()
    other.disconnect()
    print(
        "private keyring search, deletion, locked remainder, prompt cancellation and restart passed"
    )


asyncio.run(main(sys.argv[1]))
