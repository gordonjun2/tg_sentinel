#!/usr/bin/env python3
"""DM a one-time main-group invite link (from the user account) to every user in a CSV.

    python dm_main_invite.py --limit 3 --send   # test batch
    python dm_main_invite.py --send             # full run (use --resume-from to skip done)
Without --send it is a dry run (no links created, nothing sent).
"""
import argparse, asyncio, csv, logging, random, sys, time
from pathlib import Path

import telegram
from pyrogram import Client, utils
from pyrogram.errors import FloodWait, RPCError

from config import BOT_TOKEN, TARGET_GROUP_ID, TELEGRAM_API_KEY, TELEGRAM_HASH

logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s", level=logging.INFO, stream=sys.stdout)
log = logging.getLogger("dm_main_invite")
logging.getLogger("httpx").setLevel(logging.WARNING)


def get_peer_type(peer_id: int) -> str:
    s = str(peer_id)
    if not s.startswith("-"):
        return "user"
    return "channel" if s.startswith("-100") else "chat"


utils.get_peer_type = get_peer_type

ROOT = Path(__file__).resolve().parent
DEFAULT_CSV = ROOT / "in_1004485655316_not_in_1002726933739.csv"


def message_text(link: str) -> str:
    return (
        "Hi, I am Gordon from SISC.\n\n"
        f"You have been invited to join the main group! Click here to join: {link}"
    )


async def main(a):
    with open(a.csv, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    done = set()
    if a.resume_from:
        with open(a.resume_from, encoding="utf-8", newline="") as f:
            done = {r["user_id"] for r in csv.DictReader(f) if r["action"] == "dmed"}
    rows = [r for r in rows if r["user_id"] not in done]
    if a.limit:
        rows = rows[: a.limit]
    log.info("%d recipient(s)%s", len(rows), "" if a.send else " (DRY RUN)")
    if not a.send:
        for r in rows:
            log.info("  %s @%s", r["user_id"], r["telegram_username"])
        log.info("Sample:\n%s", message_text("https://t.me/+<one-time link>"))
        return

    bot = telegram.Bot(BOT_TOKEN)
    results = []
    async with Client(a.session, api_id=TELEGRAM_API_KEY, api_hash=TELEGRAM_HASH) as c:
        me = await c.get_me()
        log.info("Sending as %s (@%s). Starting in 5s.", me.first_name, me.username)
        await asyncio.sleep(5)
        for i, r in enumerate(rows, 1):
            uid = int(r["user_id"])
            action, detail = "", ""
            try:
                m = await bot.get_chat_member(TARGET_GROUP_ID, uid)
                if m.status in ("member", "administrator", "creator"):
                    action, detail = "already_member", ""
            except telegram.error.BadRequest:
                pass
            if not action:
                try:
                    link = (await bot.create_chat_invite_link(TARGET_GROUP_ID, member_limit=1)).invite_link
                    try:
                        await c.send_message(uid, message_text(link))
                        action = "dmed"
                    except FloodWait as e:
                        if e.value > a.max_flood_wait:
                            action, detail = "flood_aborted", f"FloodWait {e.value}s"
                            results.append({**r, "action": action, "detail": detail})
                            log.error("Flood wait %ds too long, stopping", e.value)
                            try:
                                await bot.revoke_chat_invite_link(TARGET_GROUP_ID, link)
                            except Exception:
                                pass
                            break
                        await asyncio.sleep(e.value)
                        await c.send_message(uid, message_text(link))
                        action = "dmed"
                    except RPCError as e:
                        action, detail = "dm_failed", f"{type(e).__name__}: {e}"
                        try:
                            await bot.revoke_chat_invite_link(TARGET_GROUP_ID, link)
                        except Exception:
                            pass
                except Exception as e:
                    action, detail = "error", f"{type(e).__name__}: {e}"
            results.append({**r, "action": action, "detail": detail})
            log.info("[%d/%d] %s @%s: %s %s", i, len(rows), r["user_id"], r["telegram_username"], action, detail)
            if action == "dmed":
                await asyncio.sleep(a.delay + random.uniform(0, a.delay * 0.5))

    out = ROOT / time.strftime("main_invite_report_%Y%m%d-%H%M%S.csv")
    with open(out, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["user_id", "telegram_username", "tg_first_name", "action", "detail"], extrasaction="ignore")
        w.writeheader()
        w.writerows(results)
    log.info("Report: %s", out.name)


p = argparse.ArgumentParser()
p.add_argument("--csv", default=str(DEFAULT_CSV))
p.add_argument("--session", default="group_inviter")
p.add_argument("--limit", type=int, default=0)
p.add_argument("--resume-from")
p.add_argument("--delay", type=float, default=30.0)
p.add_argument("--max-flood-wait", type=int, default=600)
p.add_argument("--send", action="store_true")
asyncio.run(main(p.parse_args()))
