import asyncio
from types import SimpleNamespace

import bot


def _update(data):
    return SimpleNamespace(callback_query=SimpleNamespace(data=data))


def test_same_key_runs_serially_different_keys_in_parallel():
    events = []

    @bot.serialize_by(bot._admin_decision_key)
    async def handler(update, context):
        events.append(("start", update.callback_query.data))
        await asyncio.sleep(0.05)
        events.append(("end", update.callback_query.data))

    async def run():
        await asyncio.gather(
            handler(_update("approve_main_1"), None),
            handler(_update("approve_sub_1"), None),
            handler(_update("approve_main_2"), None),
        )

    asyncio.run(run())
    # user 1's two clicks never overlap
    u1 = [e for e in events if e[1].endswith("_1")]
    assert [k for k, _ in u1] == ["start", "end", "start", "end"]
    # user 2 started before user 1's first click finished
    assert events.index(("start", "approve_main_2")) < events.index(("end", "approve_main_1"))
