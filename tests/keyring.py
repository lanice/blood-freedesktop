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
    # A different provider owning the GNOME name cannot suppress Dismiss.
    await other.request_name("org.gnome.keyring")
    dismissed = asyncio.Event()
    errors = []

    def handle(m):
        if m.message_type != MessageType.METHOD_CALL:
            return False
        assert m.destination == bus.unique_name
        calls.append(m.member)
        if m.member == "ReadAlias":
            assert m.body == ["default"]
            return Message.new_method_return(
                m, "o", ["/" if mode == "create" else ROOT + "/collection/test"]
            )
        if m.member == "CreateCollection":
            assert m.body[1] == "default"
            return Message.new_method_return(m, "oo", ["/", PROMPT])
        if m.member == "Get":
            assert m.body == ["org.freedesktop.Secret.Collection", "Locked"]
            return Message.new_method_return(m, "v", [Variant("b", False)])
        if m.member == "OpenSession":
            assert m.body[0] == "dh-ietf1024-sha256-aes128-cbc-pkcs7"
            assert m.body[1].signature == "ay" and len(m.body[1].value) == 128
            if mode == "reject":
                return Message.new_error(
                    m, "org.freedesktop.DBus.Error.NotSupported", "fixture"
                )
            return Message.new_method_return(
                m, "vo", [Variant("s", ""), ROOT + "/session/1"]
            )
        if m.member == "SearchItems":
            assert m.body == [{"fixture": "local", "purpose": "check"}]
            if mode == "collection":
                return Message.new_method_return(
                    m, "aoao", [[ROOT + "/collection/test"], []]
                )
            return Message.new_method_return(m, "aoao", [list(unlocked), list(locked)])
        if m.member == "Unlock":
            assert m.body == [[LOCKED]]
            path = "/no" if mode == "path" else PROMPT
            if mode == "nested":
                path += "/other"
            return Message.new_method_return(m, "aoo", [[], path])
        if m.member == "Delete":
            assert m.path in unlocked
            if mode == "vanished":
                return Message.new_error(
                    m, "org.freedesktop.Secret.Error.NoSuchObject", "gone"
                )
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
                if mode == "create":
                    result = Variant("o", ROOT + "/collection/test")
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
        "plain",
        "reject",
        "create",
        "search",
        "absent",
        "locked",
        "denied",
        "path",
        "nested",
        "collection",
        "malformed",
        "dismiss",
        "cancel",
        "timeout",
        "lost",
        "delete",
        "vanished",
        "remaining",
        "unlock",
    ]:
        os.environ["MODE"] = mode
        calls = []
        dismissed.clear()
        unlocked = (
            [ITEM]
            if mode in ("search", "locked", "delete", "remaining", "vanished")
            else []
        )
        locked = (
            [] if mode in ("absent", "delete", "remaining", "vanished") else [LOCKED]
        )
        await run(binary)
        if mode in ("plain", "reject", "create"):
            assert calls.count("OpenSession") == 1 and "CreateItem" not in calls
        if mode in ("cancel", "timeout"):
            await asyncio.wait_for(dismissed.wait(), 1)
        if mode == "lost":
            await bus.request_name(NAME)
        if mode == "vanished":
            assert calls.count("Delete") == 1 and calls.count("SearchItems") == 1
        elif mode in ("locked", "delete", "remaining", "unlock"):
            assert calls.count("Delete") == 1 and calls.count("SearchItems") == 2
        else:
            assert "Delete" not in calls
        if mode in ("nested", "path", "collection"):
            assert "Prompt" not in calls and "Dismiss" not in calls
        if mode == "locked":
            assert "Unlock" not in calls
        assert not errors
    bus.disconnect()
    other.disconnect()
    print(
        "private keyring search, deletion, locked remainder, prompt cancellation and restart passed"
    )


asyncio.run(main(sys.argv[1]))
