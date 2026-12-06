"""Connections (Rose /connect): manage your group from the bot's PM.

/connect in a group gives a deep-link button; in PM, /connect <chat id>
connects directly. /mygroup opens the management panel (view notes, rules,
blocklist and settings of the connected group)."""

import html
import logging

from pyrogram import enums, filters, types

from ghelp import app, emojis
from ghelp.emojis import EMOJI_IDS
from ghelp.selfdel import autodel_reply
from ghelp.database import db
from ghelp.helpers import concise_bot_text, ikb, ikm, is_admin, require_admin

logger = logging.getLogger(__name__)
PRE = ["/", "?", "!", "."]
_KEY = "connections"  # global store: uid -> {current, previous, recent}


@autodel_reply
async def _reply(m: types.Message, text: str, **kwargs):
    return await m.reply_text(
        concise_bot_text(text), parse_mode=enums.ParseMode.HTML, **kwargs)


async def _get_conn(uid: int) -> int | None:
    conns = (await db.get(_KEY)) or {}
    value = conns.get(str(uid))
    return value.get("current") if isinstance(value, dict) else value


async def _set_conn(uid: int, chat_id: int) -> None:
    conns = (await db.get(_KEY)) or {}
    old = conns.get(str(uid))
    if isinstance(old, dict):
        recent = [chat_id] + [x for x in old.get("recent", []) if x != chat_id]
        conns[str(uid)] = {"current": chat_id, "previous": old.get("current"),
                           "recent": recent[:10]}
    else:
        conns[str(uid)] = {"current": chat_id, "previous": old, "recent": [chat_id]}
    await db.set(_KEY, conns)


async def _del_conn(uid: int) -> None:
    conns = (await db.get(_KEY)) or {}
    value = conns.get(str(uid))
    if isinstance(value, dict):
        if value.get("current") is not None:
            value["previous"] = value["current"]
        value["current"] = None
        conns[str(uid)] = value
        await db.set(_KEY, conns)
    elif conns.pop(str(uid), None) is not None:
        await db.set(_KEY, conns)


async def _recent(uid: int) -> list[int]:
    value = ((await db.get(_KEY)) or {}).get(str(uid), [])
    return value.get("recent", []) if isinstance(value, dict) else ([value] if value else [])


async def _title(chat_id: int) -> str:
    try:
        chat = await app.get_chat(chat_id)
        return html.escape(chat.title or str(chat_id))
    except Exception:
        return str(chat_id)


@app.on_message(filters.group & filters.command("connect", prefixes=PRE))
async def connect_group(_, m: types.Message):
    if not await require_admin(m):
        return
    try:
        me = await app.get_me()
        pm_url = f"https://t.me/{me.username}?start=cx_{m.chat.id}"
    except Exception:
        pm_url = None
    kb_rows = []
    if pm_url:
        kb_rows.append([
            ikb(" Manage in PM", url=pm_url, style=enums.ButtonStyle.SUCCESS, icon_custom_emoji_id=EMOJI_IDS["door"]),
            ikb(" Group Settings", callback_data="gh:cfg:main", style=enums.ButtonStyle.PRIMARY, icon_custom_emoji_id=EMOJI_IDS["gear"]),
        ])
    else:
        kb_rows.append([
            ikb(" Group Settings", callback_data="gh:cfg:main", style=enums.ButtonStyle.PRIMARY, icon_custom_emoji_id=EMOJI_IDS["gear"]),
        ])
    kb_rows.append([ikb(" Close", callback_data="gh:close", style=enums.ButtonStyle.DANGER, icon_custom_emoji_id=EMOJI_IDS["cross"])])
    title = await _title(m.chat.id)
    if not m.from_user:
        await _reply(
            m,
            f"{emojis.PIN}  <b>{title}</b> (<code>{m.chat.id}</code>)\n"
            f"<blockquote>Anonymous admins must tap <b>Manage in PM</b> below.</blockquote>",
            reply_markup=ikm(kb_rows),
        )
        return
    await _set_conn(m.from_user.id, m.chat.id)
    await _reply(
        m,
        f"{emojis.CHECK}  <b>Connected to {title}</b> (<code>{m.chat.id}</code>)\n"
        f"<blockquote>Tap <b>Manage in PM</b> to edit settings privately, or open <b>Group Settings</b> right here.</blockquote>",
        reply_markup=ikm(kb_rows),
    )


@app.on_message(filters.private & filters.command("connect", prefixes=PRE))
async def connect_pm(_, m: types.Message):
    if not m.from_user:
        return
    if len(m.command) < 2:
        recent = await _recent(m.from_user.id)
        if not recent:
            await _reply(
                m,
                f"{emojis.PIN}  <b>No recently connected chats.</b>\n"
                f"<blockquote>Send <code>/connect &lt;chat_id&gt;</code> or use the Group Picker below.</blockquote>",
                reply_markup=ikm([[
                    ikb(" Pick Group", callback_data="dmc:groups:0", style=enums.ButtonStyle.SUCCESS, icon_custom_emoji_id=EMOJI_IDS["users"]),
                    ikb(" Close", callback_data="gh:close", style=enums.ButtonStyle.DANGER, icon_custom_emoji_id=EMOJI_IDS["cross"]),
                ]]),
            )
        else:
            rows = []
            lines = []
            for cid in recent[:6]:
                t = await _title(cid)
                lines.append(f"• <code>{cid}</code> — {t}")
                rows.append([ikb(f" Connect: {t[:28]}", callback_data=f"gh:cx:go:{cid}", style=enums.ButtonStyle.PRIMARY, icon_custom_emoji_id=EMOJI_IDS["users"])])
            rows.append([
                ikb(" Pick Group", callback_data="dmc:groups:0", style=enums.ButtonStyle.SUCCESS, icon_custom_emoji_id=EMOJI_IDS["search"]),
                ikb(" Close", callback_data="gh:close", style=enums.ButtonStyle.DANGER, icon_custom_emoji_id=EMOJI_IDS["cross"]),
            ])
            await _reply(
                m,
                f"{emojis.USERS}  <b>Recently connected</b>\n<blockquote>" + "\n".join(lines) + "</blockquote>",
                reply_markup=ikm(rows),
            )
        return
    try:
        target = m.command[1]
        chat = await app.get_chat(int(target) if target.lstrip("-").isdigit() else target)
        chat_id = chat.id
    except Exception:
        await _reply(m, "Error: that chat could not be found.")
        return
    if not await is_admin(chat_id, m.from_user.id):
        await _reply(m, "Blocked: you're not an admin of that group.")
        return
    await _set_conn(m.from_user.id, chat_id)
    await _reply(m, f"Success: connected to <b>{await _title(chat_id)}</b> "
                    f"(<code>{chat_id}</code>).\nUse /mygroup to manage it.")


async def serve_deeplink(m: types.Message, payload: str) -> bool:
    """Handle /start connect_<chat> or /start cx_<chat> from group connect buttons."""
    if payload.startswith("connect_"):
        raw_cid = payload[8:]
    elif payload.startswith("cx_"):
        raw_cid = payload[3:]
    else:
        return False
    try:
        chat_id = int(raw_cid)
    except ValueError:
        return True
    if not m.from_user:
        return True
    if not await is_admin(chat_id, m.from_user.id):
        await _reply(m, "Blocked: you're not an admin of that group.")
        return True
    await _set_conn(m.from_user.id, chat_id)
    await _reply(
        m,
        f"{emojis.CHECK}  <b>Connected to {await _title(chat_id)}</b> (<code>{chat_id}</code>)\n"
        f"<blockquote>Choose what to inspect or manage in PM:</blockquote>",
        reply_markup=_panel_kb(),
    )
    return True


@app.on_message(filters.private & filters.command("disconnect", prefixes=PRE))
async def disconnect(_, m: types.Message):
    if not m.from_user:
        return
    await _del_conn(m.from_user.id)
    await _reply(m, "Success: disconnected.")


@app.on_message(filters.private & filters.command("reconnect", prefixes=PRE))
async def reconnect(_, m: types.Message):
    if not m.from_user:
        return
    value = ((await db.get(_KEY)) or {}).get(str(m.from_user.id))
    previous = value.get("previous") if isinstance(value, dict) else value
    if not previous:
        await _reply(m, "Info: no previously connected chat.")
        return
    if not await is_admin(previous, m.from_user.id):
        await _reply(m, "Blocked: you're no longer an admin of that group.")
        return
    await _set_conn(m.from_user.id, previous)
    await _reply(m, f"Success: reconnected to <b>{await _title(previous)}</b>.")


@app.on_message(filters.private & filters.command("connection", prefixes=PRE))
async def connection(_, m: types.Message):
    if not m.from_user:
        return
    chat_id = await _get_conn(m.from_user.id)
    if not chat_id:
        await _reply(m, "Info: no active connection. Use /connect first.")
        return
    await _reply(m, f"Connected to <b>{await _title(chat_id)}</b> "
                    f"(<code>{chat_id}</code>).")


def _panel_kb() -> types.InlineKeyboardMarkup:
    return ikm([
        [
            ikb(" Notes", callback_data="gh:cx:notes", style=enums.ButtonStyle.PRIMARY, icon_custom_emoji_id=EMOJI_IDS["notes"]),
            ikb(" Rules", callback_data="gh:cx:rules", style=enums.ButtonStyle.PRIMARY, icon_custom_emoji_id=EMOJI_IDS["pin"]),
        ],
        [
            ikb(" Blocklist", callback_data="gh:cx:blacklist", style=enums.ButtonStyle.PRIMARY, icon_custom_emoji_id=EMOJI_IDS["lock"]),
            ikb(" Interactive Settings", callback_data="gh:cx:settings", style=enums.ButtonStyle.SUCCESS, icon_custom_emoji_id=EMOJI_IDS["gear"]),
        ],
        [
            ikb(" Switch Group", callback_data="dmc:groups:0", style=enums.ButtonStyle.PRIMARY, icon_custom_emoji_id=EMOJI_IDS["users"]),
            ikb(" Close", callback_data="gh:close", style=enums.ButtonStyle.DANGER, icon_custom_emoji_id=EMOJI_IDS["cross"]),
        ],
    ])


@app.on_message(filters.private & filters.command("mygroup", prefixes=PRE))
async def mygroup(_, m: types.Message):
    if not m.from_user:
        return
    chat_id = await _get_conn(m.from_user.id)
    if not chat_id:
        await _reply(
            m,
            f"{emojis.PIN}  <b>No active connection.</b>\n"
            f"<blockquote>Tap <b>Pick Group</b> below or send <code>/connect &lt;chat_id&gt;</code>.</blockquote>",
            reply_markup=ikm([[
                ikb(" Pick Group", callback_data="dmc:groups:0", style=enums.ButtonStyle.SUCCESS, icon_custom_emoji_id=EMOJI_IDS["users"]),
                ikb(" Close", callback_data="gh:close", style=enums.ButtonStyle.DANGER, icon_custom_emoji_id=EMOJI_IDS["cross"]),
            ]]),
        )
        return
    await _reply(
        m,
        f"{emojis.USERS}  <b>{await _title(chat_id)}</b>\n<blockquote>Choose what to view or configure:</blockquote>",
        reply_markup=_panel_kb(),
    )


@app.on_callback_query(filters.regex(r"^gh:cx:"))
async def cx_cb(_, q: types.CallbackQuery):
    try:
        if not q.from_user or not q.message:
            return
        uid = q.from_user.id
        what = (q.data or "").removeprefix("gh:cx:")
        if what.startswith("go:"):
            target_cid = int(what.split(":")[1])
            if not await is_admin(target_cid, uid):
                return await q.answer("You are not an admin in that group.", show_alert=True)
            await _set_conn(uid, target_cid)
            title = await _title(target_cid)
            await q.message.edit_text(
                f"{emojis.CHECK}  <b>Connected to {title}</b>\n<blockquote>Choose what to view or configure:</blockquote>",
                parse_mode=enums.ParseMode.HTML,
                reply_markup=_panel_kb(),
            )
            return await q.answer(f"Connected to {title[:32]}")

        chat_id = await _get_conn(uid)
        if not chat_id:
            await q.answer("No active connection — /connect first.", show_alert=True)
            return
        if not await is_admin(chat_id, uid):
            await q.answer("You're no longer an admin of that group.",
                           show_alert=True)
            return
        cfg = await db.get_chat(chat_id)
        title = await _title(chat_id)
        back = ikm([[
            ikb(" Back", callback_data="gh:cx:main", style=enums.ButtonStyle.PRIMARY, icon_custom_emoji_id=EMOJI_IDS["back"]),
            ikb(" Close", callback_data="gh:close", style=enums.ButtonStyle.DANGER, icon_custom_emoji_id=EMOJI_IDS["cross"]),
        ]])
        if what == "notes":
            names = sorted((cfg.get("notes") or {}).keys())
            text = ("<b>Notes:</b> " + ", ".join(f"<code>#{html.escape(n)}</code>"
                    for n in names)) if names else "Info: no notes saved."
        elif what == "rules":
            rules = str(cfg.get("rules") or "")
            text = f"<b>Rules:</b>\n\n{rules}" if rules else "Info: no rules set."
        elif what == "blacklist":
            words = cfg.get("blacklist") or []
            text = ("<b>Blocklist:</b> " + ", ".join(f"<code>{html.escape(w)}</code>"
                    for w in words[:50])) if words else "Info: blocklist is empty."
        elif what == "settings":
            from ghelp.plugins.settings_hub import render_panel
            stext, skb = await render_panel(chat_id, title, "main")
            await q.message.edit_text(stext, parse_mode=enums.ParseMode.HTML, reply_markup=skb)
            await q.answer()
            return
        else:
            await q.message.edit_text(
                f"{emojis.USERS}  <b>{title}</b>\n<blockquote>Choose what to view or configure:</blockquote>",
                parse_mode=enums.ParseMode.HTML,
                reply_markup=_panel_kb(),
            )
            await q.answer()
            return
        await q.message.edit_text(
            f"{emojis.USERS}  <b>{title}</b>\n\n<blockquote>{text}</blockquote>",
            parse_mode=enums.ParseMode.HTML,
            reply_markup=back,
        )
        await q.answer()
    except Exception as exc:
        logger.info("connect cb: %s", exc)
        try:
            await q.answer("Could not load that.", show_alert=True)
        except Exception:
            pass
