"""Message channels for approvals away from the PC; prefs pick one (R9)."""

from __future__ import annotations

from typing import Optional

from product_desk.channels.base import MessageChannel
from product_desk.prefs import Prefs


class ChannelError(ValueError):
    """A channel set up wrongly in prefs, worded for the owner."""


def make_channel(prefs: Prefs) -> Optional[MessageChannel]:
    """The channel named in prefs (`telegram` today), or None when none is set up."""
    cfg = prefs.channel
    if not cfg:
        return None
    kind = cfg.get("kind")
    if kind == "telegram":
        from product_desk.channels.telegram import TelegramChannel
        token, chat_id = cfg.get("token"), cfg.get("chat_id")
        if not token or not chat_id:
            raise ChannelError(f"{prefs.path}: key 'channel': telegram needs 'token' and 'chat_id'")
        return TelegramChannel(str(token), int(chat_id))
    raise ChannelError(f"{prefs.path}: key 'channel.kind': unknown channel '{kind}' (known: telegram)")
