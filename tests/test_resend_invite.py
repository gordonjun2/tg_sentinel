import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import telegram

import bot
from user_models import UserData, UserState


def _update(text):
    msg = SimpleNamespace(text=text, reply_text=AsyncMock())
    return SimpleNamespace(
        effective_chat=SimpleNamespace(id=bot.ADMIN_GROUP_ID), message=msg
    ), msg


def _user(state=UserState.APPROVED, group="sub"):
    u = MagicMock(spec=UserData)
    u.state, u.approval_group, u.username, u.user_id = state, group, "bob", 7
    return u


def _run(monkeypatch, user, member_status="left"):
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
    upd, msg = _update("/resend_invite 7")
    asyncio.run(bot.resend_invite_command(upd, ctx))
    return sent, revoke, msg


def test_resends_to_sub_group(monkeypatch):
    sent, revoke, msg = _run(monkeypatch, _user())
    assert revoke.await_args.args[2] == bot.TARGET_SUB_GROUP_ID
    sent.assert_awaited_once()
    assert "sub group" in msg.reply_text.await_args.args[0]


def test_not_approved_sends_nothing(monkeypatch):
    sent, revoke, _ = _run(monkeypatch, _user(state=UserState.PENDING_APPROVAL))
    sent.assert_not_awaited()
    revoke.assert_not_awaited()


def test_already_member_sends_nothing(monkeypatch):
    sent, revoke, _ = _run(monkeypatch, _user(), member_status="member")
    sent.assert_not_awaited()
    revoke.assert_not_awaited()
