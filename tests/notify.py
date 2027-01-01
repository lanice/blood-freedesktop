"""A simulated notification server. Run via scripts/private."""

import asyncio
import os
import sys

from dbus_fast import Message, MessageType
from dbus_fast.aio import MessageBus
from peer import isolated, run

NAME = "org.freedesktop.Notifications"
OBJECT = "/org/freedesktop/Notifications"
BODY = "a < b && \"c\" > 'd'\n<b>bold</b> &amp; ☃"
ESCAPED = "a &lt; b &amp;&amp; \"c\" &gt; 'd'\n&lt;b&gt;bold&lt;/b&gt; &amp;amp; ☃"
ASKED = ["GetCapabilities"]
SENT = ["GetCapabilities", "Notify"]
MODES = {
    "invalid": [],
    "literal": SENT,
    "markup": SENT,
    "defaults": SENT,
    "malformed": SENT,
    "empty": SENT,
    "refused": SENT,
    "cancel": SENT,
    "timeout": SENT,
    "lost": SENT,
    "early": ASKED,
    "stalled": ASKED,
    "unimplemented": ASKED,
    "capabilities-malformed": ASKED,
    "capabilities-refused": ASKED,
}


async def main(binary):
    bus = await MessageBus(bus_address=isolated()).connect()
    os.environ["MODE"] = "absent"
    await run(binary)
    await bus.request_name(NAME)
    calls = []
    errors = []

    def capabilities(m):
        assert m.signature == "" and m.body == []
        if mode in ("early", "stalled"):
            return True
        if mode == "unimplemented":
            return Message.new_error(
                m, "org.freedesktop.DBus.Error.UnknownMethod", "synthetic"
            )
        if mode == "capabilities-refused":
            return Message.new_error(
                m, "org.freedesktop.DBus.Error.Failed", "synthetic"
            )
        if mode == "capabilities-malformed":
            return Message.new_method_return(m, "s", ["body-markup"])
        names = [
            "actions",
            "body",
            "body-markup" if mode == "markup" else "body-images",
        ]
        return Message.new_method_return(m, "as", [names])

    def notify(m):
        assert m.signature == "susssasa{sv}i"
        app, replaces, icon, summary, body, actions, hints, expiry = m.body
        assert summary == "No window <☃> & co"
        assert replaces == 0 and actions == [] and expiry == -1
        assert hints["urgency"].signature == "y"
        if mode == "defaults":
            assert (app, icon, body) == ("", "", "")
            assert hints["urgency"].value == 1 and len(hints) == 1
        else:
            assert (app, icon) == ("Blood Test", "dialog-error")
            assert body == (ESCAPED if mode == "markup" else BODY)
            assert hints["urgency"].value == 2 and len(hints) == 2
            assert hints["desktop-entry"].signature == "s"
            assert hints["desktop-entry"].value == "org.example.BloodTest"
        if mode == "refused":
            return Message.new_error(
                m, "org.freedesktop.DBus.Error.Failed", "synthetic"
            )
        if mode == "malformed":
            return Message.new_method_return(m, "s", ["wrong"])
        if mode == "empty":
            return Message.new_method_return(m)
        if mode == "lost":
            asyncio.create_task(bus.release_name(NAME))
        if mode in ("cancel", "timeout", "lost"):
            return True
        return Message.new_method_return(m, "u", [7])

    def observe(m):
        if m.message_type != MessageType.METHOD_CALL:
            return False
        try:
            assert m.destination == bus.unique_name
            assert m.interface == NAME and m.path == OBJECT
            calls.append(m.member)
            return {"GetCapabilities": capabilities, "Notify": notify}[m.member](m)
        except Exception as e:
            errors.append(e)
            raise

    bus.add_message_handler(observe)
    for mode, expected in MODES.items():
        os.environ["MODE"] = mode
        calls.clear()
        await run(binary)
        assert not errors and calls == expected, (mode, errors, calls)
        if mode == "lost":
            await bus.request_name(NAME)
    bus.disconnect()
    print(
        "notification text, markup, refusal, malformed data, cancel, timeout and owner loss passed"
    )


if __name__ == "__main__":
    asyncio.run(main(*sys.argv[1:]))
