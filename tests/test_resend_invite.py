import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import bot


def _run(monkeypatch, memberships, text="/resend_invite 7", member_status="left"):
    monkeypatch.setattr(bot.db, "get_group_memberships", lambda uid: memberships)
    user = MagicMock()
    monkeypatch.setattr(bot.db, "get_user", lambda uid: user)
    sent = AsyncMock()
    monkeypatch.setattr(bot, "send_rich_message", sent)
    revoke = AsyncMock(return_value="https://t.me/+new")
    monkeypatch.setattr(bot, "revoke_and_create_invite_link", revoke)
    ctx = SimpleNamespace(
        bot=SimpleNamespace(
            get_chat_member=AsyncMock(return_value=SimpleNamespace(status=member_status))
        )
    )
    msg = SimpleNamespace(text=text, reply_text=AsyncMock())
    upd = SimpleNamespace(
        effective_chat=SimpleNamespace(id=bot.ADMIN_GROUP_ID), message=msg
    )
    asyncio.run(bot.resend_invite_command(upd, ctx))
    return sent, revoke, msg


ROW = [{"telegram_group_id": 1, "username": "bob", "status": "member", "left_at": None}]


def test_member_gets_main_invite(monkeypatch):
    sent, revoke, msg = _run(monkeypatch, ROW)
    assert revoke.await_args.args[2] == bot.TARGET_GROUP_ID
    sent.assert_awaited_once()
    assert "main group" in msg.reply_text.await_args.args[0]


def test_not_in_group_members_sends_nothing(monkeypatch):
    sent, revoke, _ = _run(monkeypatch, [])
    sent.assert_not_awaited()
    revoke.assert_not_awaited()


def test_already_in_target_group_sends_nothing(monkeypatch):
    sent, revoke, _ = _run(monkeypatch, ROW, member_status="member")
    sent.assert_not_awaited()
    revoke.assert_not_awaited()
