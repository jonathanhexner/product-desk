"""Telegram, the first message channel: outbound long-poll to the Bot API, no open port (R9)."""

from __future__ import annotations

import asyncio
import logging
from typing import Any, AsyncIterator, Dict, List, Optional

import httpx

from product_desk.channels.base import ApprovalRequest, ChannelReply

logger = logging.getLogger(__name__)
# httpx logs every request URL at INFO, and the Bot API URL holds the bot token: keep httpx to warnings.
logging.getLogger("httpx").setLevel(logging.WARNING)

API = "https://api.telegram.org"
POLL_S = 25
MAX_TEXT = 3500                         # Telegram allows 4096; leave room for the header


def _short(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 3] + "..."


class TelegramChannel:
    name = "telegram"

    def __init__(self, token: str, chat_id: int, transport: Optional[httpx.AsyncBaseTransport] = None,
                 retry_s: float = 5.0) -> None:
        self.chat_id = chat_id
        self.retry_s = retry_s
        self._http = httpx.AsyncClient(base_url=f"{API}/bot{token}/", transport=transport, timeout=POLL_S + 10)
        self._offset = 0

    async def _call(self, method: str, **params: Any) -> Any:
        r = await self._http.post(method, json=params)
        body = r.json()
        if not body.get("ok"):
            # The token is in the URL, never in this message.
            raise RuntimeError(f"telegram {method}: {body.get('description', r.status_code)}")
        return body["result"]

    async def send_text(self, text: str) -> None:
        await self._call("sendMessage", chat_id=self.chat_id, text=_short(text, MAX_TEXT))

    async def send_approval(self, request: ApprovalRequest) -> None:
        lines = [f"[{request.project}]"]
        rid = request.request_id
        if request.kind == "question":
            first = request.questions[0] if request.questions else {}
            lines.append("Claude asks: " + str(first.get("question", "")))
            options = first.get("options", []) if len(request.questions) == 1 and not first.get("multiSelect") else []
            keyboard: List[List[Dict[str, str]]] = [
                [{"text": _short(str(o.get("label", "")), 60), "callback_data": f"q:{rid}:{i}"}] for i, o in enumerate(options)]
            if not keyboard:
                lines.append("(Answer this one on the desk.)")
        else:
            if request.kind == "plan":
                lines.append("Claude's plan is ready:")
                lines.append(_short(request.plan, 2500))
            else:
                lines.append(f"Claude wants to use {request.tool_name}: {request.target}")
                if request.summary:
                    lines.append(request.summary)
            if request.reason:
                lines.append(f"Why it asks: {request.reason}")
            keyboard = [[{"text": "Approve", "callback_data": f"a:{rid}"}, {"text": "Deny", "callback_data": f"d:{rid}"}]]
        params: Dict[str, Any] = {"chat_id": self.chat_id, "text": _short("\n".join(lines), MAX_TEXT)}
        if keyboard:
            params["reply_markup"] = {"inline_keyboard": keyboard}
        await self._call("sendMessage", **params)

    async def _updates(self) -> List[Dict[str, Any]]:
        updates = await self._call("getUpdates", offset=self._offset, timeout=POLL_S,
                                   allowed_updates=["message", "callback_query"])
        if updates:
            self._offset = updates[-1]["update_id"] + 1
        return updates

    def _parse(self, update: Dict[str, Any]) -> Optional[ChannelReply]:
        if "callback_query" in update:
            cq = update["callback_query"]
            chat = (cq.get("message") or {}).get("chat", {}).get("id")
            if chat != self.chat_id:
                return None
            data = str(cq.get("data", ""))
            parts = data.split(":")
            if parts[0] in ("a", "d") and len(parts) == 2:
                return ChannelReply(kind="approve" if parts[0] == "a" else "deny", request_id=parts[1])
            if parts[0] == "q" and len(parts) == 3:
                return ChannelReply(kind="approve", request_id=parts[1], text=f"option:{parts[2]}")
            return None
        message = update.get("message") or {}
        if message.get("chat", {}).get("id") != self.chat_id:
            return None
        text = str(message.get("text", "")).strip()
        command, _, rest = text.partition(" ")
        command = command.split("@")[0].lower()
        if command == "/ask" and rest.strip():
            return ChannelReply(kind="ask", text=rest.strip())
        if command == "/status":
            return ChannelReply(kind="status")
        if command == "/stop":
            return ChannelReply(kind="stop")
        return ChannelReply(kind="status", text="help") if text.startswith("/") else None

    async def replies(self) -> AsyncIterator[ChannelReply]:
        while True:
            try:
                updates = await self._updates()
            except (httpx.HTTPError, RuntimeError, ValueError) as exc:
                logger.warning("telegram poll failed: %s; retrying in %.0f s", exc, self.retry_s)
                await asyncio.sleep(self.retry_s)
                continue
            for update in updates:
                reply = self._parse(update)
                if reply is None:
                    logger.info("telegram: ignored an update from another chat or without a command")
                    continue
                if "callback_query" in update:
                    try:
                        await self._call("answerCallbackQuery", callback_query_id=update["callback_query"]["id"])
                    except (httpx.HTTPError, RuntimeError):
                        pass
                yield reply

    async def close(self) -> None:
        await self._http.aclose()
