import os
from datetime import datetime, timezone

# Config/database import requires a full env; stub before importing bot.
_REQUIRED_ENV = {
    "BOT_TOKEN": "1:tok",
    "ADMIN_GROUP_ID": "-1001",
    "TARGET_GROUP_ID": "-1002",
    "TARGET_SUB_GROUP_ID": "-1003",
    "GOOGLE_DRIVE_MAIN_FOLDER_ID": "x",
    "GOOGLE_DRIVE_DISCUSSION_INSIGHTS_FOLDER_ID": "x",
    "GOOGLE_DRIVE_TRANSCRIPTIONS_FOLDER_ID": "x",
    "TELEGRAM_API_KEY": "x",
    "TELEGRAM_HASH": "x",
    "FIRECRAWL_API_KEY": "x",
    "MINI_APP_URL": "https://serendip.sisc.club",
}
for _key, _value in _REQUIRED_ENV.items():
    os.environ.setdefault(_key, _value)

from database import UserData, UserState
from bot import (
    begin_apply_survey,
    member_start_owns_reply,
    resolve_start_branch,
)
from onboarding_copy import survey_question_markdown
from config import SURVEY_QUESTIONS


def _user(*, state: UserState, current_question: int, answers: dict) -> UserData:
    return UserData(
        user_id=1,
        username="tester",
        state=state,
        current_question=current_question,
        answers=dict(answers),
        join_datetime=datetime.now(timezone.utc),
        invite_links=[],
    )


def test_resolve_start_branch_matrix():
    assert resolve_start_branch(is_member=True, state=UserState.IDLE) == "member"
    assert (
        resolve_start_branch(is_member=False, state=UserState.APPROVED)
        == "approved_invite"
    )
    assert (
        resolve_start_branch(is_member=False, state=UserState.PENDING_APPROVAL)
        == "pending"
    )
    assert (
        resolve_start_branch(is_member=False, state=UserState.PENDING_REJECTION)
        == "pending"
    )
    assert (
        resolve_start_branch(is_member=False, state=UserState.IN_SURVEY) == "in_survey"
    )
    assert resolve_start_branch(is_member=False, state=UserState.IDLE) == "apply"
    assert resolve_start_branch(is_member=False, state=UserState.REJECTED) == "apply"


def test_begin_apply_survey_eligible_idle_resets_and_starts_q1():
    user = _user(state=UserState.IDLE, current_question=3, answers={"0": "old"})
    started = begin_apply_survey(user)
    assert started is not None
    assert started.state == UserState.IN_SURVEY
    assert started.current_question == 0
    assert started.answers == {}
    q1 = survey_question_markdown(0, len(SURVEY_QUESTIONS), SURVEY_QUESTIONS[0])
    assert "Question 1 of" in q1
    assert SURVEY_QUESTIONS[0] in q1


def test_begin_apply_survey_eligible_rejected_resets():
    user = _user(state=UserState.REJECTED, current_question=2, answers={"0": "x"})
    started = begin_apply_survey(user)
    assert started is not None
    assert started.state == UserState.IN_SURVEY
    assert started.current_question == 0
    assert started.answers == {}


def test_begin_apply_survey_pending_does_not_reset():
    answers = {"0": "keep"}
    user = _user(
        state=UserState.PENDING_APPROVAL, current_question=5, answers=answers
    )
    assert begin_apply_survey(user) is None
    assert user.state == UserState.PENDING_APPROVAL
    assert user.current_question == 5
    assert user.answers == {"0": "keep"}


def test_begin_apply_survey_in_survey_does_not_reset():
    answers = {"0": "partial"}
    user = _user(state=UserState.IN_SURVEY, current_question=2, answers=answers)
    assert begin_apply_survey(user) is None
    assert user.state == UserState.IN_SURVEY
    assert user.current_question == 2
    assert user.answers == {"0": "partial"}


def test_begin_apply_survey_approved_does_not_reset():
    answers = {"0": "done"}
    user = _user(state=UserState.APPROVED, current_question=4, answers=answers)
    assert begin_apply_survey(user) is None
    assert user.state == UserState.APPROVED
    assert user.current_question == 4
    assert user.answers == {"0": "done"}


def test_member_start_owns_reply_matrix():
    # Deep-link /start is answered by Serendip's main menu (shared bot):
    # the gate bot stays silent so the group link is not sent twice.
    assert member_start_owns_reply(deep_link=True) is False
    # Plain /start is handled only here: it must return the group link.
    assert member_start_owns_reply(deep_link=False) is True


import asyncio
from types import SimpleNamespace

from bot import find_target_membership


class _FakeBot:
    def __init__(self, statuses, chats):
        self._statuses = statuses
        self._chats = chats

    async def get_chat_member(self, group_id, user_id):
        status = self._statuses[group_id]
        if isinstance(status, Exception):
            raise status
        return SimpleNamespace(status=status)

    async def get_chat(self, group_id):
        return self._chats[group_id]


from bot import TARGET_GROUP_IDS

_MAIN, _SUB = TARGET_GROUP_IDS
_CHATS = {
    _MAIN: SimpleNamespace(username="main", invite_link=None),
    _SUB: SimpleNamespace(username=None, invite_link="https://t.me/+sub"),
}


def _membership(statuses):
    return asyncio.run(find_target_membership(_FakeBot(statuses, _CHATS), 1))


def test_membership_main_group():
    assert _membership({_MAIN: "member", _SUB: "left"}) == (True, "https://t.me/main")


def test_membership_sub_group_only_uses_sub_link():
    assert _membership({_MAIN: "left", _SUB: "member"}) == (True, "https://t.me/+sub")


def test_membership_main_lookup_error_falls_through_to_sub():
    assert _membership({_MAIN: RuntimeError("x"), _SUB: "member"}) == (
        True,
        "https://t.me/+sub",
    )


def test_membership_neither_group():
    assert _membership({_MAIN: "left", _SUB: "kicked"}) == (False, None)
