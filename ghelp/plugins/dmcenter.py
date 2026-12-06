"""Command centre in the bot's DM — every command usable without a group.

/commands opens a categorised browser. Each category lists real Maki Guard
commands with usage; PM users can pick & connect a group directly via the
interactive Group Picker and jump straight into /settings.
"""

import html

from pyrogram import enums, filters, types

from ghelp import app, emojis
from ghelp.config import config
from ghelp.database import db
from ghelp.emojis import EMOJI_IDS
from ghelp.helpers import ikb, ikm, is_admin

_PRE = ["/", "!", "?", "."]
_GROUPS_PER_PAGE = 8

# category key -> (label, emoji_attr, icon_id_key, [(command, usage, description), ...])
CATS: dict[str, tuple] = {
    "settings": ("Settings & Control", "GEAR", "gear", [
        ("settings", "/settings", "Interactive control hub for your group"),
        ("connect", "/connect [chat_id]", "Link a group for PM management"),
        ("mygroup", "/mygroup", "Inspect & configure connected group in PM"),
        ("disconnect", "/disconnect", "End PM group connection"),
        ("locks", "/locks", "Paginated 52-type content lock panel"),
        ("mediadelete", "/mediadelete on|off", "Delete unapproved member media"),
        ("linkdel", "/linkdel", "Owner panel to auto-delete links + warn"),
        ("autorequest", "/autorequest", "Manage pending join requests & mode"),
        ("approval", "/approval on|off", "Require admin approval for newcomers"),
        ("shield", "/shield", "AI media scan, badwords & piracy guard"),
        ("editguard", "/editguard", "Delete edited messages safely"),
        ("nightmode", "/nightmode", "Scheduled quiet hours panel"),
        ("autodel", "/autodel", "Auto-delete command replies"),
        ("cleanservice", "/cleanservice on|off", "Remove join/leave service messages"),
    ]),
    "mod": ("Moderation", "SWORD", "sword", [
        ("ban", "/ban (reply|id)", "Ban a user"),
        ("sban", "/sban (reply|id)", "Silent ban"),
        ("tban", "/tban (reply|id) <time>", "Temporary ban"),
        ("dban", "/dban (reply)", "Delete the message and ban"),
        ("unban", "/unban (reply|id)", "Unban a user"),
        ("kick", "/kick (reply|id)", "Kick a user"),
        ("mute", "/mute (reply|id)", "Mute a user"),
        ("tmute", "/tmute (reply|id) <time>", "Temporary mute"),
        ("unmute", "/unmute (reply|id)", "Unmute a user"),
        ("warn", "/warn (reply) <reason>", "Warn a user"),
        ("dwarn", "/dwarn (reply) <reason>", "Delete message and warn"),
        ("swarn", "/swarn (reply) <reason>", "Silent warn"),
        ("unwarn", "/unwarn (reply)", "Remove a warning"),
        ("warns", "/warns (reply)", "Show a user's warnings"),
        ("resetwarn", "/resetwarn (reply)", "Clear warnings"),
        ("setwarnlimit", "/setwarnlimit <n>", "Warnings before punishment"),
        ("setwarnmode", "/setwarnmode ban|kick|mute", "Action when limit is reached"),
    ]),
    "admin": ("Admin tools", "CROWN", "crown", [
        ("pin", "/pin (reply)", "Pin a message"),
        ("permapin", "/permapin <text>", "Pin persistent custom message"),
        ("unpin", "/unpin", "Unpin message"),
        ("unpinall", "/unpinall", "Unpin all pinned messages"),
        ("pinned", "/pinned", "Link to last pinned message"),
        ("promote", "/promote (reply)", "Promote a user"),
        ("fullpromote", "/fullpromote (reply)", "Promote with full rights"),
        ("promotepowers", "/promotepowers", "Choose default /promote permissions"),
        ("demote", "/demote (reply)", "Demote an admin"),
        ("adminlist", "/adminlist", "List group admins"),
        ("userlist", "/userlist", "List tracked members"),
        ("del", "/del (reply)", "Delete replied message"),
        ("purge", "/purge (reply)", "Delete up to replied message"),
        ("spurge", "/spurge <n>", "Delete N messages after reply"),
        ("chatlink", "/chatlink", "Get group invite link"),
        ("settitle", "/settitle <text>", "Set group title"),
        ("setgpic", "/setgpic (reply photo)", "Set group photo"),
        ("rmgpic", "/rmgpic", "Remove group photo"),
        ("setdescription", "/setdescription <text>", "Set group description"),
    ]),
    "locks": ("Locks & filters", "LOCK", "lock", [
        ("lock", "/lock <types>", "Lock content types"),
        ("unlock", "/unlock <types>", "Unlock content types"),
        ("locks", "/locks", "Open interactive lock grid"),
        ("antiflood", "/antiflood", "Flood & raid panel / on|off"),
        ("setflood", "/setflood <n>", "Set flood threshold"),
        ("nightmode", "/nightmode", "Night schedule panel / on|off"),
        ("cleaner", "/cleaner on|off", "Delete service messages"),
        ("antichannel", "/antichannel on|off", "Delete channel posts"),
        ("antibanall", "/antibanall on|off", "Alert & guard on mass bans"),
        ("reports", "/reports on|off", "Toggle @admin & /report"),
        ("addblacklist", "/addblacklist <word>", "Block a word or sticker"),
        ("unblacklist", "/unblacklist <word>", "Remove word from blocklist"),
        ("blacklists", "/blacklists", "List blocked words"),
        ("filter", "/filter <key> <reply>", "Add auto-reply filter"),
        ("stopfilter", "/stopfilter <key>", "Remove a filter"),
        ("filters", "/filters", "List active filters"),
    ]),
    "greet": ("Greetings & Rules", "SPARKLES", "sparkles", [
        ("welcome", "/welcome", "Welcome panel / on|off|preview"),
        ("setwelcome", "/setwelcome <text|reply>", "Set welcome message"),
        ("resetwelcome", "/resetwelcome", "Reset welcome message"),
        ("cleanwelcome", "/cleanwelcome on|off", "Delete previous welcome"),
        ("goodbye", "/goodbye on|off", "Toggle goodbye messages"),
        ("setgoodbye", "/setgoodbye <text|reply>", "Set goodbye message"),
        ("cleangoodbye", "/cleangoodbye on|off", "Delete previous goodbye"),
        ("rules", "/rules", "Show group rules"),
        ("setrules", "/setrules <text>", "Set group rules"),
        ("resetrules", "/resetrules", "Clear group rules"),
        ("privaterules", "/privaterules on|off", "Send rules in PM button"),
        ("setrulesbutton", "/setrulesbutton <text>", "Rename CAPTCHA rules button"),
    ]),
    "util": ("Utilities & Fun", "PIN", "pin", [
        ("id", "/id", "Show user & chat IDs"),
        ("info", "/info (reply|id)", "Inspect user profile & rights"),
        ("ping", "/ping", "Latency & uptime check"),
        ("stats", "/stats", "Bot statistics"),
        ("notes", "/notes", "List saved notes"),
        ("save", "/save <name> (reply)", "Save a note"),
        ("get", "/get <name>", "Fetch a note"),
        ("clear", "/clear <name>", "Delete a saved note"),
        ("afk", "/afk [reason]", "Mark yourself away"),
        ("tagall", "/tagall <text>", "Mention group members cleanly"),
        ("report", "/report [reason]", "Alert admins about a message"),
        ("q", "/q (reply)", "Render message quote sticker"),
        ("shayri", "/shayri", "Random shayari"),
        ("aqquote", "/aqquote", "Random anime quote"),
        ("write", "/write <text>", "Write text onto paper image"),
        ("chatfight", "/chatfight", "Live chat activity battle"),
        ("clearme", "/clearme", "Self-delete your recent messages"),
        ("export", "/export [categories]", "Export group backup JSON"),
        ("import", "/import [categories]", "Restore group backup JSON"),
    ]),
    "owner": ("Owner & Fleet", "KEY", "key", [
        ("owner", "/owner", "Master owner console"),
        ("manage", "/manage <chat_id>", "Silent group admin console"),
        ("ginfo", "/ginfo <chat_id>", "Live bot rights & group info"),
        ("gsay", "/gsay <chat_id> <text>", "Speak inside a group as Maki"),
        ("groups", "/groups [refresh]", "Tracked groups fleet overview"),
        ("bans", "/bans <chat_id>", "List banned users in a group"),
        ("chatlink", "/chatlink <chat_id>", "Export invite link silently"),
        ("massban", "/massban <chat_id>", "Silent confirmed mass-ban console"),
        ("broadcast", "/broadcast (reply)", "Broadcast to all tracked groups"),
        ("gban", "/gban (reply|id)", "Global ban across groups"),
        ("gunban", "/gunban (reply|id)", "Lift global ban"),
        ("addsudo", "/addsudo (reply|id)", "Grant sudo access"),
        ("delsudo", "/delsudo (reply|id)", "Revoke sudo access"),
        ("listsudo", "/listsudo", "List sudo users"),
        ("power", "/power", "Assistant group rights scan"),
        ("refreshgroups", "/refreshgroups", "Sync stored groups with Telegram"),
        ("leavechat", "/leavechat <chat_id>", "Make Maki leave a chat"),
        ("unbanall", "/unbanall", "Unban all banned users in group"),
        ("unmuteall", "/unmuteall", "Unmute all muted users in group"),
        ("clearzombies", "/clearzombies", "Ban deleted accounts in group"),
        ("kickdumbs", "/kickdumbs", "Kick members without username"),
    ]),
}

_CAT_ROWS = [["settings", "mod"], ["admin", "locks"], ["greet", "util"], ["owner"]]


def _is_owner(uid: int) -> bool:
    return bool(uid and uid == config.OWNER_ID)


async def _connected_line(uid: int) -> str:
    try:
        from ghelp.plugins.connect import resolve_chat
        cid, title = await resolve_chat(uid)
        if cid:
            return f"{emojis.CHECK}  <b>Connected:</b> {html.escape(title or str(cid))} (<code>{cid}</code>)"
    except Exception:
        pass
    return f"{emojis.PIN}  <b>Connected:</b> <i>None selected</i>"


async def _eligible_groups(uid: int) -> list[tuple[int, str]]:
    chats = await db.all_chats()
    owner_flag = _is_owner(uid)
    rows: list[tuple[int, str]] = []
    for cid_s, rec in chats.items():
        if not str(cid_s).lstrip("-").isdigit():
            continue
        cid = int(cid_s)
        title = str((rec or {}).get("title") or cid_s)
        if owner_flag:
            rows.append((cid, title))
            continue
        try:
            if await is_admin(cid, uid):
                rows.append((cid, title))
        except Exception:
            continue
    rows.sort(key=lambda item: item[1].lower())
    return rows


async def _menu_kb(uid: int) -> types.InlineKeyboardMarkup:
    rows = []
    for pair in _CAT_ROWS:
        row = []
        for key in pair:
            if key == "owner" and not _is_owner(uid):
                continue
            label, _, icon_key, items = CATS[key]
            row.append(ikb(
                f" {label} ({len(items)})",
                callback_data=f"dmc:cat:{key}",
                style=enums.ButtonStyle.PRIMARY,
                icon_custom_emoji_id=EMOJI_IDS[icon_key],
            ))
        if row:
            rows.append(row)
    rows.append([
        ikb(" Pick Group", callback_data="dmc:groups:0", style=enums.ButtonStyle.SUCCESS, icon_custom_emoji_id=EMOJI_IDS["users"]),
        ikb(" Group Settings", callback_data="gh:cfg:main", style=enums.ButtonStyle.PRIMARY, icon_custom_emoji_id=EMOJI_IDS["gear"]),
    ])
    rows.append([
        ikb(" Close", callback_data="dmc:close", style=enums.ButtonStyle.DANGER, icon_custom_emoji_id=EMOJI_IDS["cross"]),
    ])
    return ikm(rows)


async def _cat_text(key: str, uid: int) -> str:
    label, emoji_attr, _, items = CATS[key]
    if key == "owner" and not _is_owner(uid):
        return f"{emojis.KEY}  <b>Owner</b>\n\n<blockquote>These commands are owner-only.</blockquote>"
    icon = getattr(emojis, emoji_attr, emojis.PIN)
    conn = await _connected_line(uid)
    lines = [f"{icon}  <b>{html.escape(label)}</b>", conn, "", "<blockquote expandable>"]
    for _, usage, desc in items:
        lines.append(f"• <code>{html.escape(usage)}</code> — <i>{html.escape(desc)}</i>")
    lines.append("</blockquote>")
    lines.append(f"\n{emojis.GEAR}  <i>Pick a connected group below to manage its settings live from DM.</i>")
    return "\n".join(lines)


def _cat_kb() -> types.InlineKeyboardMarkup:
    return ikm([
        [
            ikb(" Pick Group", callback_data="dmc:groups:0", style=enums.ButtonStyle.SUCCESS, icon_custom_emoji_id=EMOJI_IDS["users"]),
            ikb(" Settings", callback_data="gh:cfg:main", style=enums.ButtonStyle.PRIMARY, icon_custom_emoji_id=EMOJI_IDS["gear"]),
        ],
        [
            ikb(" Back", callback_data="dmc:menu", style=enums.ButtonStyle.PRIMARY, icon_custom_emoji_id=EMOJI_IDS["back"]),
            ikb(" Close", callback_data="dmc:close", style=enums.ButtonStyle.DANGER, icon_custom_emoji_id=EMOJI_IDS["cross"]),
        ],
    ])


async def _groups_panel(uid: int, page: int = 0) -> tuple[str, types.InlineKeyboardMarkup]:
    groups = await _eligible_groups(uid)
    conn = await _connected_line(uid)
    if not groups:
        text = (
            f"{emojis.USERS}  <b>Group Picker</b>\n"
            f"{conn}\n\n"
            f"<blockquote>No admin groups found automatically yet.\n"
            f"Run <code>/connect</code> inside any group where you are admin, "
            f"or send <code>/connect &lt;chat_id&gt;</code> here.</blockquote>"
        )
        kb = ikm([[
            ikb(" Back", callback_data="dmc:menu", style=enums.ButtonStyle.PRIMARY, icon_custom_emoji_id=EMOJI_IDS["back"]),
            ikb(" Close", callback_data="dmc:close", style=enums.ButtonStyle.DANGER, icon_custom_emoji_id=EMOJI_IDS["cross"]),
        ]])
        return text, kb

    total_pages = max(1, (len(groups) + _GROUPS_PER_PAGE - 1) // _GROUPS_PER_PAGE)
    page = max(0, min(page, total_pages - 1))
    slice_rows = groups[page * _GROUPS_PER_PAGE:(page + 1) * _GROUPS_PER_PAGE]
    try:
        from ghelp.plugins.connect import _get_conn
        active_cid = await _get_conn(uid)
    except Exception:
        active_cid = None

    text = (
        f"{emojis.USERS}  <b>Group Picker</b>  ·  <code>{len(groups)}</code> groups\n"
        f"{conn}\n\n"
        f"<blockquote>Tap any group below to connect it for <code>/settings</code> and <code>/mygroup</code>.</blockquote>"
    )
    rows = []
    for cid, title in slice_rows:
        is_cur = active_cid == cid
        rows.append([ikb(
            f" {title[:32]}",
            callback_data=f"dmc:pick:{cid}:{page}",
            style=enums.ButtonStyle.SUCCESS if is_cur else enums.ButtonStyle.PRIMARY,
            icon_custom_emoji_id=EMOJI_IDS["check"] if is_cur else EMOJI_IDS["users"],
        )])
    if total_pages > 1:
        rows.append([
            ikb(" Prev", callback_data=f"dmc:groups:{(page - 1) % total_pages}", style=enums.ButtonStyle.PRIMARY, icon_custom_emoji_id=EMOJI_IDS["back"]),
            ikb(f" {page + 1}/{total_pages}", callback_data=f"dmc:groups:{page}", icon_custom_emoji_id=EMOJI_IDS["notes"]),
            ikb(" Next", callback_data=f"dmc:groups:{(page + 1) % total_pages}", style=enums.ButtonStyle.PRIMARY, icon_custom_emoji_id=EMOJI_IDS["forward"]),
        ])
    rows.append([
        ikb(" Open Settings", callback_data="gh:cfg:main", style=enums.ButtonStyle.SUCCESS, icon_custom_emoji_id=EMOJI_IDS["gear"]),
    ])
    rows.append([
        ikb(" Back", callback_data="dmc:menu", style=enums.ButtonStyle.PRIMARY, icon_custom_emoji_id=EMOJI_IDS["back"]),
        ikb(" Close", callback_data="dmc:close", style=enums.ButtonStyle.DANGER, icon_custom_emoji_id=EMOJI_IDS["cross"]),
    ])
    return text, ikm(rows)


@app.on_message(filters.command(["commands", "cmds", "menu"], prefixes=_PRE) & filters.private)
async def commands_cmd(_, m: types.Message):
    if not m.from_user:
        return
    conn = await _connected_line(m.from_user.id)
    await m.reply_text(
        f"{emojis.BOT}  <b>ᴄᴏᴍᴍᴀɴᴅ ᴄᴇɴᴛʀᴇ</b>\n"
        f"{conn}\n\n"
        f"<blockquote>Browse verified Maki Guard commands by category, pick a group to connect, "
        f"or open <b>Group Settings</b> directly in DM.</blockquote>",
        parse_mode=enums.ParseMode.HTML,
        reply_markup=await _menu_kb(m.from_user.id),
    )


@app.on_callback_query(filters.regex(r"^dmc:menu$"))
async def dmc_menu(_, q: types.CallbackQuery):
    if not q.from_user:
        return await q.answer()
    conn = await _connected_line(q.from_user.id)
    try:
        await q.message.edit_text(
            f"{emojis.BOT}  <b>ᴄᴏᴍᴍᴀɴᴅ ᴄᴇɴᴛʀᴇ</b>\n"
            f"{conn}\n\n"
            f"<blockquote>Pick a category or manage your connected group.</blockquote>",
            parse_mode=enums.ParseMode.HTML,
            reply_markup=await _menu_kb(q.from_user.id),
        )
    except Exception:
        pass
    await q.answer()


@app.on_callback_query(filters.regex(r"^dmc:cat:([a-z]+)$"))
async def dmc_cat(_, q: types.CallbackQuery):
    if not q.from_user:
        return await q.answer()
    key = (q.data or "").split(":")[-1]
    if key not in CATS:
        return await q.answer("Unknown category.", show_alert=True)
    if key == "owner" and not _is_owner(q.from_user.id):
        return await q.answer("Owner only.", show_alert=True)
    try:
        await q.message.edit_text(
            await _cat_text(key, q.from_user.id),
            parse_mode=enums.ParseMode.HTML,
            reply_markup=_cat_kb(),
        )
    except Exception:
        pass
    await q.answer()


@app.on_callback_query(filters.regex(r"^dmc:groups:(\d+)$"))
async def dmc_groups(_, q: types.CallbackQuery):
    if not q.from_user:
        return await q.answer()
    page = int((q.data or "dmc:groups:0").split(":")[-1])
    text, kb = await _groups_panel(q.from_user.id, page=page)
    try:
        await q.message.edit_text(text, parse_mode=enums.ParseMode.HTML, reply_markup=kb)
    except Exception:
        pass
    await q.answer()


@app.on_callback_query(filters.regex(r"^dmc:pick:(-?\d+):(\d+)$"))
async def dmc_pick(_, q: types.CallbackQuery):
    if not q.from_user:
        return await q.answer()
    parts = (q.data or "").split(":")
    cid = int(parts[2])
    page = int(parts[3])
    uid = q.from_user.id
    if not _is_owner(uid):
        try:
            if not await is_admin(cid, uid):
                return await q.answer("You are no longer an admin in that group.", show_alert=True)
        except Exception:
            return await q.answer("Could not verify group admin status.", show_alert=True)
    from ghelp.plugins.connect import _set_conn, _title
    await _set_conn(uid, cid)
    title = await _title(cid)
    text, kb = await _groups_panel(uid, page=page)
    try:
        await q.message.edit_text(text, parse_mode=enums.ParseMode.HTML, reply_markup=kb)
    except Exception:
        pass
    await q.answer(f"Connected to {title[:40]}")


@app.on_callback_query(filters.regex(r"^dmc:close$"))
async def dmc_close(_, q: types.CallbackQuery):
    await q.answer()
    try:
        await q.message.delete()
    except Exception:
        pass
