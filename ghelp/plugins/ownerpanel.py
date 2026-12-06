"""Owner-only panel: group list & stats, post-as-bot, cross-group ban,
mass member ban. Every command is limited to config.OWNER_ID and is
intentionally hidden from /help (listed in HIDDEN_COMMANDS in basic.py).

Known groups are tracked two ways: chat-member updates about the bot
itself, and a passive watcher that records any group a message arrives in.
"""

import asyncio
import html
import logging
import time

from pyrogram import enums, filters, types
from pyrogram.errors import FloodWait, MessageNotModified

from ghelp import app
from ghelp.selfdel import autodel_reply
from ghelp.config import config
from ghelp.database import db
from ghelp import emojis
from ghelp.emojis import EMOJI_IDS
from ghelp.helpers import ikb, ikm, mention, resolve_user
from ghelp import restrictions
from ghelp.rich_message import edit_rich_message, get_section_blocks
from ghelp.sudo import is_sudo, sudo_users

logger = logging.getLogger(__name__)
PRE = ["/", "?", "!", "."]
_CHATS_KEY = "known_chats"     # db global: {str(chat_id): {"title": str, "admin": bool}}
_CACHE_TTL = 300               # seconds before /groups re-checks live
_MASSBAN_CAP = 1500            # never try to ban more than this in one go

_cache: dict = {"ts": 0.0, "rows": []}


def _is_owner(m: types.Message) -> bool:
    return (bool(m.from_user) and config.OWNER_ID != 0
            and m.from_user.id == config.OWNER_ID)


@autodel_reply
async def _reply(m: types.Message, text: str, **kwargs):
    return await m.reply_text(text, parse_mode=enums.ParseMode.HTML, **kwargs)


# ---- membership tracking -------------------------------------------------

async def _record(chat_id: int, title: str, admin: bool) -> None:
    def _put(chats):
        rec = chats.get(str(chat_id)) or {}
        if rec.get("title") == title and rec.get("admin") == admin:
            return False
        rec["title"] = title
        rec["admin"] = admin
        chats[str(chat_id)] = rec
        return True

    await db.mutate(_CHATS_KEY, _put, {})


async def _drop(chat_id: int) -> None:
    def _rm(chats):
        if str(chat_id) in chats:
            del chats[str(chat_id)]
            return True
        return False

    await db.mutate(_CHATS_KEY, _rm, {})


@app.on_chat_member_updated()
async def track_membership(_, u: types.ChatMemberUpdated) -> None:
    """Bot added / promoted / demoted / kicked anywhere."""
    try:
        if u.chat.type not in (enums.ChatType.GROUP, enums.ChatType.SUPERGROUP):
            return
        new = u.new_chat_member
        old = u.old_chat_member
        if new and new.user and new.user.is_self:
            if new.status in (enums.ChatMemberStatus.LEFT,
                              enums.ChatMemberStatus.BANNED):
                await _drop(u.chat.id)
            else:
                await _record(
                    u.chat.id, u.chat.title or str(u.chat.id),
                    new.status in (enums.ChatMemberStatus.ADMINISTRATOR,
                                   enums.ChatMemberStatus.OWNER),
                )
        elif old and old.user and old.user.is_self:
            # removal updates can carry only the previous participant
            await _drop(u.chat.id)
        else:
            return  # someone else's membership changed — not ours
        _cache["ts"] = 0.0  # membership changed: next /groups re-checks
    except Exception as exc:
        logger.info("track_membership: %s", exc)


@app.on_message(filters.group & ~filters.service, group=-10)
async def track_chat_passive(_, m: types.Message) -> None:
    """Catch groups the bot was added to before this tracker existed."""
    try:
        chats = await db.get(_CHATS_KEY, {})
        rec = chats.get(str(m.chat.id))
        title = m.chat.title or str(m.chat.id)
        if rec and rec.get("title") == title:
            return
        # keep a previously known admin flag; unknown otherwise (live
        # refresh in /groups fixes it)
        await _record(m.chat.id, title, bool(rec.get("admin")) if rec else False)
        _cache["ts"] = 0.0
    except Exception as exc:
        logger.info("track_chat_passive: %s", exc)


# ---- /groups -------------------------------------------------------------

def _rows_from_store(chats: dict) -> list[dict]:
    rows = [
        {"id": int(cid), "title": rec.get("title") or cid,
         "admin": bool(rec.get("admin")),
         "members": rec.get("members"), "rights": rec.get("rights") or {}}
        for cid, rec in chats.items()
    ]
    rows.sort(key=lambda r: r["title"].lower())
    return rows


async def _stored_rows() -> list[dict]:
    cached = _cache.get("rows") or []
    if cached:
        return cached
    chats = await db.get(_CHATS_KEY, {}) or {}
    rows = _rows_from_store(chats)
    known_ids = {r["id"] for r in rows}
    for raw_cid in (await db.all_chats()).keys():
        try:
            cid = int(raw_cid)
        except (TypeError, ValueError):
            continue
        if cid < 0 and cid not in known_ids:
            rows.append({"id": cid, "title": str(cid), "admin": False, "members": None, "rights": {}})
    rows.sort(key=lambda r: str(r["title"]).lower())
    return rows


def _owner_panel_text(
    rows: list[dict] | None = None,
    *,
    sudo_count: int = 0,
    restricted_count: int = 0,
    fq_count: int = 0,
) -> str:
    cached = rows if rows is not None else (_cache.get("rows") or [])
    total = len(cached)
    admin = sum(1 for r in cached if r.get("admin"))
    return (
        f"{emojis.CROWN}  <b>ᴍᴀᴋɪ ɢᴜᴀʀᴅ · ᴏᴡɴᴇʀ ᴘᴀɴᴇʟ</b>\n"
        f"{emojis.DIAMOND}  <i>sᴜᴘʀᴇᴍᴇ ᴄᴏɴᴛʀᴏʟ &amp; ғʟᴇᴇᴛ ᴏᴠᴇʀᴠɪᴇᴡ</i>\n\n"
        f"<blockquote expandable>"
        f"{emojis.STATS}  <b>ɢʀᴏᴜᴘs :</b> <code>{total}</code> "
        f"(<code>{admin}</code> ᴀᴅᴍɪɴ · <code>{max(0, total - admin)}</code> ᴍᴇᴍʙᴇʀ)\n"
        f"{emojis.SHIELD}  <b>sᴜᴅᴏ sᴛᴀғғ :</b> <code>{sudo_count}</code>  ·  "
        f"<b>ʀᴇsᴛʀɪᴄᴛᴇᴅ :</b> <code>{restricted_count}</code>  ·  "
        f"<b>ғǫ-ᴀʟʟᴏᴡᴇᴅ :</b> <code>{fq_count}</code>\n\n"
        f"{emojis.LIGHTNING}  ᴜsᴇ ᴛʜᴇ ʙᴜᴛᴛᴏɴs ʙᴇʟᴏᴡ ᴛᴏ ɪɴsᴘᴇᴄᴛ ғʟᴇᴇᴛ, "
        f"sᴜᴅᴏ, ɢʟᴏʙᴀʟ ʙᴀɴs, ʙʀᴏᴀᴅᴄᴀsᴛs &amp; ᴍᴀss ᴀᴄᴛɪᴏɴs."
        f"</blockquote>"
    )


async def _build_owner_panel_text() -> str:
    rows = await _stored_rows()
    sudos = await sudo_users()
    restr = restrictions.restricted()
    fq = await db.get("fq_allowed", []) or []
    return _owner_panel_text(
        rows,
        sudo_count=len(sudos),
        restricted_count=len(restr),
        fq_count=len(fq),
    )


def _owner_panel_kb() -> types.InlineKeyboardMarkup:
    return ikm([
        [
            ikb(
                " Stats",
                callback_data="gh:owner:stats",
                style=enums.ButtonStyle.PRIMARY,
                icon_custom_emoji_id=EMOJI_IDS["stats"],
            ),
            ikb(
                " Admin Groups",
                callback_data="gh:owner:admin",
                style=enums.ButtonStyle.PRIMARY,
                icon_custom_emoji_id=EMOJI_IDS["shield"],
            ),
        ],
        [
            ikb(
                " Groups",
                callback_data="gh:groups:view",
                style=enums.ButtonStyle.SUCCESS,
                icon_custom_emoji_id=EMOJI_IDS["users"],
            ),
            ikb(
                " Group Console",
                callback_data="gh:gc:list:0",
                style=enums.ButtonStyle.SUCCESS,
                icon_custom_emoji_id=EMOJI_IDS["gear"],
            ),
        ],
        [
            ikb(
                " Owner Console",
                callback_data="gh:help:owner",
                style=enums.ButtonStyle.PRIMARY,
                icon_custom_emoji_id=EMOJI_IDS["crown"],
            ),
            ikb(
                " Mass Actions",
                callback_data="gh:help:massowner",
                style=enums.ButtonStyle.PRIMARY,
                icon_custom_emoji_id=EMOJI_IDS["fire"],
            ),
        ],
        [
            ikb(
                " Sudo & Access",
                callback_data="gh:owner:access",
                style=enums.ButtonStyle.PRIMARY,
                icon_custom_emoji_id=EMOJI_IDS["key"],
            ),
            ikb(
                " Broadcast & Global",
                callback_data="gh:owner:global",
                style=enums.ButtonStyle.PRIMARY,
                icon_custom_emoji_id=EMOJI_IDS["bell"],
            ),
        ],
        [
            ikb(
                " Start",
                callback_data="gh:start:back",
                style=enums.ButtonStyle.DANGER,
                icon_custom_emoji_id=EMOJI_IDS["protect_back"],
            ),
            ikb(
                " Close",
                callback_data="gh:close",
                style=enums.ButtonStyle.DANGER,
                icon_custom_emoji_id=EMOJI_IDS["cross"],
            ),
        ],
    ])


async def _owner_stats_html() -> str:
    rows = await _stored_rows()
    all_chats = await db.all_chats()
    sudos = await sudo_users()
    restr = restrictions.restricted()
    fq = await db.get("fq_allowed", []) or []

    admin_cnt = sum(1 for r in rows if r.get("admin"))
    member_cnt = max(0, len(rows) - admin_cnt)
    total_notes = sum(len(c.get("notes") or {}) for c in all_chats.values())
    total_filters = sum(len(c.get("filters") or {}) for c in all_chats.values())
    total_warns = sum(len(c.get("warns") or {}) for c in all_chats.values())
    locked_chats = sum(1 for c in all_chats.values() if c.get("locks"))
    shield_chats = sum(1 for c in all_chats.values() if c.get("shield_on"))
    flood_chats = sum(1 for c in all_chats.values() if c.get("flood_on"))
    captcha_chats = sum(1 for c in all_chats.values() if c.get("captcha_on"))
    welcome_chats = sum(1 for c in all_chats.values() if c.get("welcome_on"))

    return (
        f"{emojis.STATS}  <b>ᴍᴀᴋɪ ɢᴜᴀʀᴅ · ʙᴏᴛ sᴛᴀᴛs</b>\n\n"
        f"<blockquote expandable>"
        f"{emojis.USERS}  <b>ᴋɴᴏᴡɴ ɢʀᴏᴜᴘs :</b> <code>{len(rows)}</code> "
        f"(<code>{admin_cnt}</code> ᴀᴅᴍɪɴ · <code>{member_cnt}</code> ᴍᴇᴍʙᴇʀ)\n"
        f"{emojis.GEAR}  <b>ᴄʜᴀᴛ ᴅᴀᴛᴀʙᴀsᴇs :</b> <code>{len(all_chats)}</code>\n"
        f"{emojis.CROWN}  <b>sᴜᴅᴏ sᴛᴀғғ :</b> <code>{len(sudos)}</code>  ·  "
        f"<b>ʀᴇsᴛʀɪᴄᴛᴇᴅ :</b> <code>{len(restr)}</code>  ·  "
        f"<b>ғǫ-ᴀʟʟᴏᴡᴇᴅ :</b> <code>{len(fq)}</code>\n\n"
        f"{emojis.LOCK}  <b>ʟᴏᴄᴋs :</b> <code>{locked_chats}</code>  ·  "
        f"<b>ғʟᴏᴏᴅ :</b> <code>{flood_chats}</code>  ·  "
        f"<b>sʜɪᴇʟᴅ :</b> <code>{shield_chats}</code>\n"
        f"{emojis.BOT}  <b>ᴄᴀᴘᴛᴄʜᴀ :</b> <code>{captcha_chats}</code>  ·  "
        f"<b>ᴡᴇʟᴄᴏᴍᴇ :</b> <code>{welcome_chats}</code>\n"
        f"{emojis.NOTES}  <b>ɴᴏᴛᴇs :</b> <code>{total_notes}</code>  ·  "
        f"<b>ғɪʟᴛᴇʀs :</b> <code>{total_filters}</code>  ·  "
        f"<b>ᴡᴀʀɴᴇᴅ ᴜsᴇʀs :</b> <code>{total_warns}</code>"
        f"</blockquote>"
    )


def _owner_admin_html(rows: list[dict]) -> str:
    admin_rows = [r for r in rows if r.get("admin")]
    plain_cnt = max(0, len(rows) - len(admin_rows))
    lines = [
        f"{emojis.SHIELD}  <b>ʙᴏᴛ ᴀᴅᴍɪɴ ʀɪɢʜᴛs</b>",
        f"{emojis.STATS}  <b>{len(rows)}</b> ɢʀᴏᴜᴘs · "
        f"<b>{len(admin_rows)}</b> ᴀᴅᴍɪɴ · <b>{plain_cnt}</b> ᴍᴇᴍʙᴇʀ",
        "",
    ]
    if not admin_rows:
        lines.append(
            f"<blockquote>{emojis.ALERT}  ɴᴏ ᴀᴅᴍɪɴ ɢʀᴏᴜᴘs ʀᴇᴄᴏʀᴅᴇᴅ ʏᴇᴛ. "
            f"ᴛᴀᴘ <b>ʀᴇғʀᴇsʜ ʟɪᴠᴇ</b> ᴏʀ ᴜsᴇ /groups refresh.</blockquote>"
        )
        return "\n".join(lines)

    lines.append("<blockquote expandable>")
    for i, r in enumerate(admin_rows[:20], 1):
        rights = r.get("rights") or {}
        have = [label for attr, _, label in _RIGHTS if rights.get(attr)]
        miss = [label for attr, _, label in _RIGHTS if not rights.get(attr)]
        score = f"{len(have)}/{len(_RIGHTS)}"
        lines.append(f"{emojis.CROWN}  <b>{i}. {html.escape(r['title'])}</b> <code>{r['id']}</code>")
        lines.append(f"      <code>{score}</code> ʀɪɢʜᴛs · ᴍɪssɪɴɢ: <i>{', '.join(miss) if miss else 'none'}</i>")
    if len(admin_rows) > 20:
        lines.append(f"{emojis.SPARKLES}  <i>…ᴀɴᴅ {len(admin_rows) - 20} ᴍᴏʀᴇ.</i>")
    lines.append("</blockquote>")
    return "\n".join(lines)


def _gc_list_kb(rows: list[dict], page: int = 0) -> types.InlineKeyboardMarkup:
    per = 8
    total_pages = max(1, (len(rows) + per - 1) // per)
    cur = max(0, min(page, total_pages - 1))
    slice_rows = rows[cur * per:(cur + 1) * per]
    kb_rows = []
    for i in range(0, len(slice_rows), 2):
        btn_row = []
        for r in slice_rows[i:i + 2]:
            title = str(r.get("title") or r["id"])[:20]
            icon = EMOJI_IDS["shield"] if r.get("admin") else EMOJI_IDS["user"]
            btn_row.append(ikb(
                f" {title}",
                callback_data=f"gh:gc:open:{r['id']}",
                style=enums.ButtonStyle.PRIMARY if r.get("admin") else enums.ButtonStyle.SUCCESS,
                icon_custom_emoji_id=icon,
            ))
        kb_rows.append(btn_row)
    if total_pages > 1:
        nav = []
        if cur > 0:
            nav.append(ikb(
                f" Prev ({cur}/{total_pages})",
                callback_data=f"gh:gc:list:{cur - 1}",
                style=enums.ButtonStyle.PRIMARY,
                icon_custom_emoji_id=EMOJI_IDS["protect_back"],
            ))
        if cur < total_pages - 1:
            nav.append(ikb(
                f" Next ({cur + 2}/{total_pages})",
                callback_data=f"gh:gc:list:{cur + 1}",
                style=enums.ButtonStyle.PRIMARY,
                icon_custom_emoji_id=EMOJI_IDS["forward"],
            ))
        if nav:
            kb_rows.append(nav)
    kb_rows.append([
        ikb(" Refresh Live", callback_data="gh:gc:refresh", style=enums.ButtonStyle.SUCCESS, icon_custom_emoji_id=EMOJI_IDS["replay"]),
    ])
    kb_rows.append([
        ikb(" Owner Panel", callback_data="gh:owner:panel", style=enums.ButtonStyle.PRIMARY, icon_custom_emoji_id=EMOJI_IDS["protect_back"]),
        ikb(" Close", callback_data="gh:close", style=enums.ButtonStyle.DANGER, icon_custom_emoji_id=EMOJI_IDS["cross"]),
    ])
    return ikm(kb_rows)


def _gc_group_kb(cid: int) -> types.InlineKeyboardMarkup:
    return ikm([
        [
            ikb(" Invite Link", callback_data=f"gh:gc:link:{cid}", style=enums.ButtonStyle.PRIMARY, icon_custom_emoji_id=EMOJI_IDS["tag"]),
            ikb(" Banned List", callback_data=f"gh:gc:bans:{cid}", style=enums.ButtonStyle.PRIMARY, icon_custom_emoji_id=EMOJI_IDS["lock"]),
        ],
        [
            ikb(" Silent Mass-Ban", callback_data=f"gh:gc:mbsure:{cid}", style=enums.ButtonStyle.DANGER, icon_custom_emoji_id=EMOJI_IDS["fire"]),
            ikb(" Leave Group", callback_data=f"gh:gc:leavesure:{cid}", style=enums.ButtonStyle.DANGER, icon_custom_emoji_id=EMOJI_IDS["door"]),
        ],
        [
            ikb(" All Groups", callback_data="gh:gc:list:0", style=enums.ButtonStyle.SUCCESS, icon_custom_emoji_id=EMOJI_IDS["protect_back"]),
            ikb(" Owner Panel", callback_data="gh:owner:panel", style=enums.ButtonStyle.PRIMARY, icon_custom_emoji_id=EMOJI_IDS["crown"]),
            ikb(" Close", callback_data="gh:close", style=enums.ButtonStyle.DANGER, icon_custom_emoji_id=EMOJI_IDS["cross"]),
        ],
    ])


def _owner_sub_kb(*, refresh_cb: str | None = None) -> types.InlineKeyboardMarkup:
    rows = []
    if refresh_cb:
        rows.append([
            ikb(
                " Refresh Live",
                callback_data=refresh_cb,
                style=enums.ButtonStyle.SUCCESS,
                icon_custom_emoji_id=EMOJI_IDS["replay"],
            )
        ])
    rows.append([
        ikb(
            " Owner Panel",
            callback_data="gh:owner:panel",
            style=enums.ButtonStyle.PRIMARY,
            icon_custom_emoji_id=EMOJI_IDS["protect_back"],
        ),
        ikb(
            " Close",
            callback_data="gh:close",
            style=enums.ButtonStyle.DANGER,
            icon_custom_emoji_id=EMOJI_IDS["cross"],
        ),
    ])
    return ikm(rows)


async def _owner_access_blocks() -> tuple[list[dict], str]:
    sudos = await sudo_users()
    restr = restrictions.restricted()
    intro = (
        f"Sudo admins: {len(sudos)} | Restricted users: {len(restr)}. "
        "Staff and restriction controls apply across Maki."
    )
    cmds = [
        ("/addsudo <reply|user>", "promote a trusted user to sudo staff."),
        ("/delsudo <reply|user>", "remove a user from sudo staff."),
        ("/listsudo", "show active sudo list (also /sudolist)."),
        ("/rmsudo", "clear all non-owner sudo users."),
        ("/restrict <reply|user>", "block a user from all bot features."),
        ("/unrestrict <reply|user>", "restore bot access for a restricted user."),
        ("/restricted", "list all currently restricted users."),
        ("/fqallow <reply|user>", "allow someone to fake-quote the owner."),
        ("/fqdeny <reply|user>", "revoke fake-quote permission."),
        ("/fqallowed", "list users allowed to fake-quote the owner."),
    ]
    blocks = get_section_blocks(
        "Sudo & Access Controls",
        intro,
        cmds,
        icon_id=EMOJI_IDS["shield"],
    )
    html_lines = [
        f"{emojis.SHIELD}  <b>Sᴜᴅᴏ &amp; Aᴄᴄᴇss Cᴏɴᴛʀᴏʟs</b>",
        "",
        f"<blockquote>{html.escape(intro)}</blockquote>",
        "",
    ] + [f"{emojis.PIN}  <code>{html.escape(u)}</code> — {d}" for u, d in cmds]
    return blocks, "\n".join(html_lines)


def _owner_global_blocks() -> tuple[list[dict], str]:
    intro = "Cross-group messaging, global bans and high-impact enforcement tools."
    cmds = [
        ("/broadcast <text|reply>", "send an announcement to every tracked group."),
        ("/gsay <chat_id> <text>", "post a message inside a specific group as Maki."),
        ("/gban <reply|user>", "globally ban a user across all admin groups."),
        ("/gunban <reply|user>", "lift a global ban across all admin groups."),
        ("/massban <chat_id>", "open silent confirmed mass-ban console for a group."),
    ]
    blocks = get_section_blocks(
        "Broadcast & Global Actions",
        intro,
        cmds,
        icon_id=EMOJI_IDS["bell"],
    )
    html_lines = [
        f"{emojis.BELL}  <b>Bʀᴏᴀᴅᴄᴀsᴛ &amp; Gʟᴏʙᴀʟ Aᴄᴛɪᴏɴs</b>",
        "",
        f"<blockquote>{html.escape(intro)}</blockquote>",
        "",
    ] + [f"{emojis.PIN}  <code>{html.escape(u)}</code> — {d}" for u, d in cmds]
    return blocks, "\n".join(html_lines)


def _owner_fleet_blocks() -> tuple[list[dict], str]:
    intro = "Silent DM consoles to inspect groups, links, banned members and assistant scan."
    cmds = [
        ("/manage <chat_id>", "open group console (invite link, bans, massban). Also /chatpanel."),
        ("/groups [refresh]", "view tracked groups & live admin rights."),
        ("/ginfo <chat_id>", "inspect member count, description & exact bot rights."),
        ("/bans <chat_id>", "list banned users in a group from DM."),
        ("/chatlink <chat_id>", "export group invite link silently. Also /grouplink."),
        ("/power", "scan groups via assistant account. Also /adminpower, /mygroups."),
        ("/refreshgroups", "re-verify stored groups against Telegram. Also /groupsync."),
        ("/leavechat <chat_id>", "make Maki leave a chat immediately."),
    ]
    blocks = get_section_blocks(
        "Fleet & Group Management",
        intro,
        cmds,
        icon_id=EMOJI_IDS["gear"],
    )
    html_lines = [
        f"{emojis.GEAR}  <b>Fʟᴇᴇᴛ &amp; Gʀᴏᴜᴘ Mᴀɴᴀɢᴇᴍᴇɴᴛ</b>",
        "",
        f"<blockquote>{html.escape(intro)}</blockquote>",
        "",
    ] + [f"{emojis.PIN}  <code>{html.escape(u)}</code> — {d}" for u, d in cmds]
    return blocks, "\n".join(html_lines)


def _summary_text(rows: list[dict]) -> str:
    total = len(rows)
    admin = sum(1 for r in rows if r["admin"])
    lines = [
        f"{emojis.CROWN}  <b>{html.escape(config.BOT_NAME.upper())} · ғʟᴇᴇᴛ ᴏᴠᴇʀᴠɪᴇᴡ</b>",
        f"{emojis.STATS}  <b>{total}</b> ɢʀᴏᴜᴘs — "
        f"<b>{admin}</b> ᴀᴅᴍɪɴ · <b>{total - admin}</b> ᴍᴇᴍʙᴇʀ",
        "",
        "<blockquote expandable>",
    ]
    for r in rows[:25]:
        mark = emojis.SHIELD if r["admin"] else emojis.USER
        line = f"{mark}  <b>{html.escape(r['title'])}</b> — <code>{r['id']}</code>"
        if r.get("members"):
            line += f" · <code>{r['members']:,}</code>"
        rights = r.get("rights") or {}
        if r["admin"] and rights:
            line += "\n      <i>" + ", ".join(
                label for attr, _, label in _RIGHTS if rights.get(attr)) + "</i>"
        lines.append(line)
    if total > 25:
        lines.append(f"{emojis.SPARKLES}  <i>…ᴀɴᴅ {total - 25} ᴍᴏʀᴇ.</i>")
    lines.append("</blockquote>")
    if any(r["admin"] and r.get("rights") for r in rows):
        lines += [
            "",
            f"{emojis.KEY}  <i>ʀɪɢʜᴛs: ban · delete · pin · invite · "
            "video chat · info · add admins (<code>/ginfo &lt;id&gt;</code>)</i>",
        ]
    lines += [
        "",
        f"{emojis.PIN}  <b>ᴏᴡɴᴇʀ ᴄᴏᴍᴍᴀɴᴅs :</b> "
        "<code>/ginfo &lt;id&gt;</code> · <code>/groups refresh</code> · "
        "<code>/gsay &lt;id&gt; text</code> · <code>/gban</code> · <code>/gunban</code>",
    ]
    return "\n".join(lines)


def _groups_keyboard() -> types.InlineKeyboardMarkup:
    return ikm([
        [
            ikb(
                " Refresh",
                callback_data="gh:groups:refresh",
                style=enums.ButtonStyle.PRIMARY,
                icon_custom_emoji_id=EMOJI_IDS["replay"],
            ),
            ikb(
                " Owner Panel",
                callback_data="gh:owner:panel",
                style=enums.ButtonStyle.SUCCESS,
                icon_custom_emoji_id=EMOJI_IDS["crown"],
            ),
        ],
        [
            ikb(
                " Close",
                callback_data="gh:close",
                style=enums.ButtonStyle.DANGER,
                icon_custom_emoji_id=EMOJI_IDS["cross"],
            ),
        ],
    ])


# errors that PROVE the bot is no longer in the chat — anything else is
# transient and must not delete the record
_DEFINITIVE_GONE = ("USER_NOT_PARTICIPANT", "CHANNEL_PRIVATE", "PEER_ID_INVALID",
                    "CHAT_ID_INVALID", "CHANNEL_INVALID", "CHAT_NOT_FOUND",
                    "DEACTIVATED", "KICKED")
_MAX_FLOOD_WAIT = 120  # longer waits: don't retry early, just keep old data


def _is_gone_error(exc: Exception) -> bool:
    msg = str(exc).upper()
    return any(tok in msg for tok in _DEFINITIVE_GONE)


# (attribute, unused marker, plain-word label) — labels power both cards.
_RIGHTS = [
    ("can_restrict_members", "", "ban users"),
    ("can_delete_messages", "", "delete messages"),
    ("can_pin_messages", "", "pin messages"),
    ("can_invite_users", "", "invite link"),
    ("can_manage_video_chats", "", "video chat"),
    ("can_change_info", "", "change group info"),
    ("can_promote_members", "", "add admins"),
]


def _rights_of(member) -> dict:
    """attr -> bool for the bot's admin rights in one chat."""
    if member.status == enums.ChatMemberStatus.OWNER:
        return {attr: True for attr, _, _ in _RIGHTS}
    pr = getattr(member, "privileges", None)
    return {attr: bool(getattr(pr, attr, False)) for attr, _, _ in _RIGHTS}


async def _live_refresh(chats: dict) -> list[dict]:
    """Ask Telegram for the bot's real status in every known group."""
    me = await app.get_me()
    rows: list[dict] = []
    counts_ok = True  # flips off if Telegram rate-limits the count calls
    for cid_s, rec in list(chats.items()):  # snapshot: db.get returns the live dict
        cid = int(cid_s)
        row = {"id": cid, "title": rec.get("title") or cid_s,
               "admin": bool(rec.get("admin")),  # unchecked rows keep old flag
               "gone": False}

        async def _check():
            nonlocal counts_ok
            member = await app.get_chat_member(cid, me.id)
            is_admin = member.status in (enums.ChatMemberStatus.ADMINISTRATOR,
                                         enums.ChatMemberStatus.OWNER)
            row["rights"] = _rights_of(member) if is_admin else {}
            if counts_ok:
                try:
                    row["members"] = await app.get_chat_members_count(cid)
                except FloodWait as fw:
                    wait = int(fw.value)
                    if wait <= _MAX_FLOOD_WAIT:
                        await asyncio.sleep(wait)  # honor Telegram's full delay
                        try:
                            row["members"] = await app.get_chat_members_count(cid)
                        except Exception:
                            counts_ok = False  # stop counts for this refresh
                    else:
                        counts_ok = False
                except Exception:
                    pass  # non-flood failure: just skip this chat's count
            return is_admin

        try:
            row["admin"] = await _check()
        except FloodWait as fw:
            wait = int(fw.value)
            if wait <= _MAX_FLOOD_WAIT:
                await asyncio.sleep(wait)  # honor Telegram's full delay
                try:
                    row["admin"] = await _check()
                except Exception as exc2:
                    row["gone"] = _is_gone_error(exc2)
            # longer wait: leave row unchecked with its stored flag
        except Exception as exc:
            row["gone"] = _is_gone_error(exc)
        rows.append(row)
        await asyncio.sleep(0.05)  # stay under flood limits
    return rows


async def _do_refresh(from_msg: types.Message | None = None):
    chats = await db.get(_CHATS_KEY, {})
    rows = await _live_refresh(chats)

    def _sync(store):
        changed = False
        for row in rows:
            key = str(row["id"])
            if row["gone"]:
                if key in store:
                    del store[key]
                    changed = True
            else:
                rec = store.setdefault(key, {})
                if rec.get("admin") != row["admin"]:
                    rec["admin"] = row["admin"]
                    changed = True
                if row.get("members") and rec.get("members") != row["members"]:
                    rec["members"] = row["members"]
                    changed = True
                if rec.get("rights") != row.get("rights"):
                    rec["rights"] = row.get("rights")
                    changed = True
        return changed

    await db.mutate(_CHATS_KEY, _sync, {})
    rows = [r for r in rows if not r["gone"]]
    rows.sort(key=lambda r: r["title"].lower())
    _cache.update(ts=time.time(), rows=rows)
    return rows


@app.on_message(filters.command("owner", prefixes=PRE))
async def owner_panel_cmd(_, m: types.Message):
    if not m.from_user or not _is_owner(m):
        return
    text = await _build_owner_panel_text()
    kb = _owner_panel_kb()
    if m.chat and m.chat.type != enums.ChatType.PRIVATE:
        try:
            await m.delete()
        except Exception:
            pass
        try:
            await app.send_message(
                m.from_user.id, text, parse_mode=enums.ParseMode.HTML, reply_markup=kb
            )
            return
        except Exception:
            pass
    await _reply(m, text, reply_markup=kb, preserve=True)


@app.on_callback_query(filters.regex(r"^gh:owner:(panel|stats|admin|adminlive|access|global|fleet)$"))
async def owner_panel_cb(_, q: types.CallbackQuery):
    if not q.from_user or not (config.OWNER_ID != 0 and q.from_user.id == config.OWNER_ID):
        await q.answer("Owner only.", show_alert=True)
        return
    await q.answer()
    if not q.message:
        return
    sub = (q.data or "").split(":")[-1]
    if sub == "panel":
        text = await _build_owner_panel_text()
        kb = _owner_panel_kb()
        came_from_start = bool(getattr(q.message, "photo", None)) or (
            getattr(q.message, "reply_markup", None)
            and any(
                "startgroup=" in str(getattr(btn, "url", "") or "")
                for row in getattr(q.message.reply_markup, "inline_keyboard", [])
                for btn in row
            )
        )
        if came_from_start:
            try:
                await q.message.delete()
            except Exception:
                pass
            await q.message.chat.send_message(text, parse_mode=enums.ParseMode.HTML, reply_markup=kb)
            return
        try:
            await q.message.edit_text(text, parse_mode=enums.ParseMode.HTML, reply_markup=kb)
        except Exception:
            try:
                await q.message.delete()
            except Exception:
                pass
            await q.message.chat.send_message(text, parse_mode=enums.ParseMode.HTML, reply_markup=kb)
        return

    if sub == "stats":
        text = await _owner_stats_html()
        kb = _owner_sub_kb(refresh_cb="gh:owner:stats")
        try:
            await q.message.edit_text(text, parse_mode=enums.ParseMode.HTML, reply_markup=kb)
        except Exception:
            pass
        return

    if sub in ("admin", "adminlive"):
        if sub == "adminlive":
            try:
                await q.message.edit_text(
                    f"{emojis.SHIELD}  <b>ʙᴏᴛ ᴀᴅᴍɪɴ ʀɪɢʜᴛs</b>\n\n<i>sᴄᴀɴɴɪɴɢ ʟɪᴠᴇ ɢʀᴏᴜᴘ ʀɪɢʜᴛs...</i>",
                    parse_mode=enums.ParseMode.HTML,
                    reply_markup=_owner_sub_kb(),
                )
            except Exception:
                pass
            rows = await _do_refresh()
        else:
            rows = await _stored_rows()
            if not rows:
                rows = await _do_refresh()
        text = _owner_admin_html(rows)
        kb = _owner_sub_kb(refresh_cb="gh:owner:adminlive")
        try:
            await q.message.edit_text(text, parse_mode=enums.ParseMode.HTML, reply_markup=kb)
        except Exception:
            pass
        return

    if sub == "access":
        blocks, fallback = await _owner_access_blocks()
        kb = _owner_sub_kb()
    elif sub == "global":
        blocks, fallback = _owner_global_blocks()
        kb = _owner_sub_kb()
    else:
        blocks, fallback = _owner_fleet_blocks()
        kb = _owner_sub_kb(refresh_cb="gh:groups:refresh")

    res = await edit_rich_message(q.message.chat.id, q.message.id, blocks, reply_markup=kb)
    if res.get("ok") or "not modified" in str(res.get("description", "")).lower():
        return
    try:
        await q.message.edit_text(fallback, parse_mode=enums.ParseMode.HTML, reply_markup=kb)
    except Exception:
        pass


@app.on_callback_query(filters.regex(r"^gh:groups:view$"))
async def groups_view_cb(_, q: types.CallbackQuery):
    if not q.from_user or not await is_sudo(q.from_user.id):
        await q.answer("Staff only.", show_alert=True)
        return
    await q.answer()
    if not q.message:
        return
    rows = await _stored_rows()
    if not rows:
        rows = await _do_refresh()
    try:
        await q.message.edit_text(
            _summary_text(rows),
            parse_mode=enums.ParseMode.HTML,
            reply_markup=_groups_keyboard(),
        )
    except Exception:
        pass


@app.on_callback_query(filters.regex(r"^gh:gc:(list:-?\d+|refresh|open:-?\d+|link:-?\d+|bans:-?\d+|unban:-?\d+:\d+|mbsure:-?\d+|mbok:-?\d+|leavesure:-?\d+|leaveok:-?\d+)$"))
async def group_console_cb(_, q: types.CallbackQuery):
    if not q.from_user or not (config.OWNER_ID != 0 and q.from_user.id == config.OWNER_ID):
        await q.answer("Owner only.", show_alert=True)
        return
    await q.answer()
    if not q.message:
        return
    parts = (q.data or "").split(":")
    act = parts[2] if len(parts) > 2 else "list"

    if act in ("list", "refresh"):
        if act == "refresh":
            try:
                await q.message.edit_text(
                    f"{emojis.GEAR}  <b>ɢʀᴏᴜᴘ ᴄᴏɴsᴏʟᴇ</b>\n\n<i>ʀᴇғʀᴇsʜɪɴɢ ɢʀᴏᴜᴘs...</i>",
                    parse_mode=enums.ParseMode.HTML,
                    reply_markup=_owner_sub_kb(),
                )
            except Exception:
                pass
            rows = await _do_refresh()
            page = 0
        else:
            rows = await _stored_rows()
            if not rows:
                rows = await _do_refresh()
            page = max(0, int(parts[3])) if len(parts) > 3 else 0
        admin_cnt = sum(1 for r in rows if r.get("admin"))
        text = (
            f"{emojis.GEAR}  <b>ɢʀᴏᴜᴘ ᴄᴏɴsᴏʟᴇ</b>\n\n"
            f"<blockquote>"
            f"{emojis.STATS}  <b>{len(rows)}</b> ɢʀᴏᴜᴘs (<b>{admin_cnt}</b> ᴀᴅᴍɪɴ) — "
            f"ᴛᴀᴘ ᴀɴʏ ɢʀᴏᴜᴘ ʙᴇʟᴏᴡ ᴛᴏ ᴍᴀɴᴀɢᴇ ɪᴛ."
            f"</blockquote>"
        )
        try:
            await q.message.edit_text(text, parse_mode=enums.ParseMode.HTML, reply_markup=_gc_list_kb(rows, page))
        except Exception:
            pass
        return

    cid = int(parts[3])
    rows = await _stored_rows()
    rec = next((r for r in rows if r["id"] == cid), {})
    title = html.escape(str(rec.get("title") or cid))

    if act == "open":
        members = "?"
        uname = "private"
        have, miss = [], []
        status_line = f"{emojis.USER}  <b>ʀᴏʟᴇ :</b> ᴍᴇᴍʙᴇʀ"
        try:
            chat = await app.get_chat(cid)
            title = html.escape(chat.title or str(cid))
            if getattr(chat, "members_count", None):
                members = f"{chat.members_count:,}"
            if getattr(chat, "username", None):
                uname = f"@{chat.username}"
            me = await app.get_me()
            member = await app.get_chat_member(cid, me.id)
            if member.status == enums.ChatMemberStatus.OWNER:
                status_line = f"{emojis.CROWN}  <b>ʀᴏʟᴇ :</b> ᴏᴡɴᴇʀ"
            elif member.status == enums.ChatMemberStatus.ADMINISTRATOR:
                status_line = f"{emojis.SHIELD}  <b>ʀᴏʟᴇ :</b> ᴀᴅᴍɪɴ"
            rdict = _rights_of(member)
            have = [lbl for attr, _, lbl in _RIGHTS if rdict.get(attr)]
            miss = [lbl for attr, _, lbl in _RIGHTS if not rdict.get(attr)]
        except Exception as exc:
            status_line = f"{emojis.ALERT}  <code>{html.escape(type(exc).__name__)}</code>"
        text = (
            f"{emojis.GEAR}  <b>{title}</b>\n"
            f"{emojis.ID}  <code>{cid}</code> · {uname} · <code>{members}</code> ᴍᴇᴍʙᴇʀs\n"
            f"{status_line}\n\n"
            f"<blockquote>"
            f"{emojis.CHECK}  <b>ʀɪɢʜᴛs ({len(have)}/{len(_RIGHTS)}):</b> {', '.join(have) or '—'}\n"
            f"{emojis.CROSS}  <b>ᴍɪssɪɴɢ:</b> {', '.join(miss) or 'none'}"
            f"</blockquote>"
        )
        try:
            await q.message.edit_text(text, parse_mode=enums.ParseMode.HTML, reply_markup=_gc_group_kb(cid))
        except Exception:
            pass
        return

    if act == "link":
        try:
            link = await app.export_chat_invite_link(cid)
            msg_txt = (
                f"{emojis.TAG}  <b>ɪɴᴠɪᴛᴇ ʟɪɴᴋ · {title}</b>\n\n"
                f"<blockquote><code>{html.escape(link)}</code></blockquote>"
            )
        except Exception as exc:
            msg_txt = f"{emojis.ALERT}  <b>ᴄᴀɴɴᴏᴛ ᴇxᴘᴏʀᴛ ʟɪɴᴋ :</b> <code>{html.escape(type(exc).__name__)}</code>"
        try:
            await q.message.edit_text(msg_txt, parse_mode=enums.ParseMode.HTML, reply_markup=_gc_group_kb(cid))
        except Exception:
            pass
        return

    if act in ("bans", "unban"):
        if act == "unban":
            uid = int(parts[4])
            try:
                await app.unban_chat_member(cid, uid)
            except Exception as exc:
                await q.answer(f"Failed: {type(exc).__name__}", show_alert=True)
                return
        ban_btns = []
        n = 0
        try:
            async for mem in app.get_chat_members(cid, filter=enums.ChatMembersFilter.BANNED):
                if not mem.user:
                    continue
                n += 1
                if len(ban_btns) < 12:
                    lbl = (mem.user.first_name or str(mem.user.id))[:22]
                    ban_btns.append([ikb(f" Unban {lbl}", callback_data=f"gh:gc:unban:{cid}:{mem.user.id}", style=enums.ButtonStyle.PRIMARY, icon_custom_emoji_id=EMOJI_IDS["check"])])
                if n >= 50:
                    break
        except Exception as exc:
            await q.message.edit_text(f"{emojis.ALERT}  <code>{html.escape(type(exc).__name__)}</code>", parse_mode=enums.ParseMode.HTML, reply_markup=_gc_group_kb(cid))
            return
        if not ban_btns:
            await q.message.edit_text(
                f"{emojis.CHECK}  <b>ɴᴏ ʙᴀɴɴᴇᴅ ᴜsᴇʀs</b> in <b>{title}</b>.",
                parse_mode=enums.ParseMode.HTML,
                reply_markup=_gc_group_kb(cid),
            )
            return
        ban_btns.append([
            ikb(" Back to Group", callback_data=f"gh:gc:open:{cid}", style=enums.ButtonStyle.SUCCESS, icon_custom_emoji_id=EMOJI_IDS["protect_back"]),
            ikb(" Owner Panel", callback_data="gh:owner:panel", style=enums.ButtonStyle.PRIMARY, icon_custom_emoji_id=EMOJI_IDS["crown"]),
        ])
        await q.message.edit_text(
            f"{emojis.LOCK}  <b>ʙᴀɴɴᴇᴅ ɪɴ {title}</b> (<code>{n}</code>) — ᴛᴀᴘ ᴛᴏ ᴜɴʙᴀɴ",
            parse_mode=enums.ParseMode.HTML,
            reply_markup=ikm(ban_btns),
        )
        return

    if act == "mbsure":
        await q.message.edit_text(
            f"{emojis.FIRE}  <b>sɪʟᴇɴᴛ ᴍᴀss-ʙᴀɴ ᴀʟʟ ᴍᴇᴍʙᴇʀs?</b>\n\n"
            f"<blockquote><b>{title}</b> (<code>{cid}</code>)\n"
            f"ᴀᴅᴍɪɴs &amp; ᴀssɪsᴛᴀɴᴛ ᴀʀᴇ sᴋɪᴘᴘᴇᴅ. ɴᴏᴛʜɪɴɢ ɪs ᴘᴏsᴛᴇᴅ ɪɴ ᴛʜᴇ ɢʀᴏᴜᴘ.</blockquote>",
            parse_mode=enums.ParseMode.HTML,
            reply_markup=ikm([
                [ikb(" Confirm Mass-Ban", callback_data=f"gh:gc:mbok:{cid}", style=enums.ButtonStyle.DANGER, icon_custom_emoji_id=EMOJI_IDS["fire"])],
                [ikb(" Cancel", callback_data=f"gh:gc:open:{cid}", style=enums.ButtonStyle.PRIMARY, icon_custom_emoji_id=EMOJI_IDS["protect_back"])],
            ]),
        )
        return

    if act == "mbok":
        await q.message.edit_text(f"{emojis.FIRE}  <b>ᴄᴏʟʟᴇᴄᴛɪɴɢ ᴍᴇᴍʙᴇʀs...</b>", parse_mode=enums.ParseMode.HTML)
        from ghelp.plugins.manage import _run_massban
        await _run_massban(q.from_user.id, cid, q.message)
        return

    if act == "leavesure":
        await q.message.edit_text(
            f"{emojis.ALERT}  <b>ʟᴇᴀᴠᴇ {title}?</b>\n<code>{cid}</code>",
            parse_mode=enums.ParseMode.HTML,
            reply_markup=ikm([
                [ikb(" Confirm Leave", callback_data=f"gh:gc:leaveok:{cid}", style=enums.ButtonStyle.DANGER, icon_custom_emoji_id=EMOJI_IDS["door"])],
                [ikb(" Cancel", callback_data=f"gh:gc:open:{cid}", style=enums.ButtonStyle.PRIMARY, icon_custom_emoji_id=EMOJI_IDS["protect_back"])],
            ]),
        )
        return

    if act == "leaveok":
        try:
            await app.leave_chat(cid)
        except Exception:
            pass
        await _drop(cid)
        rows = await _stored_rows()
        await q.message.edit_text(
            f"{emojis.CHECK}  <b>ʟᴇғᴛ {title}</b> (<code>{cid}</code>).",
            parse_mode=enums.ParseMode.HTML,
            reply_markup=_gc_list_kb(rows, 0),
        )


@app.on_message(filters.command("groups", prefixes=PRE))
async def groups_cmd(_, m: types.Message):
    if not m.from_user or not await is_sudo(m.from_user.id):
        return
    chats = await db.get(_CHATS_KEY, {})
    if not chats:
        await _reply(m, "Info: no groups known yet — the bot notes a group "
                        "when it's added there or a message arrives.")
        return
    force = len(m.command) > 1 and m.command[1].lower() in ("refresh", "live")
    if force or time.time() - _cache["ts"] > _CACHE_TTL or not _cache["rows"]:
        status = await _reply(m, f"Checking {len(chats)} groups live…",
                           preserve=True)
        try:
            rows = await _do_refresh()
            await status.edit_text(_summary_text(rows),
                                   parse_mode=enums.ParseMode.HTML,
                                   reply_markup=_groups_keyboard())
        except Exception:
            try:
                await status.delete()
            except Exception:
                pass
            raise
    else:
        await _reply(m, _summary_text(_cache["rows"]),
                     reply_markup=_groups_keyboard())


@app.on_callback_query(filters.regex(r"^gh:groups:refresh$"))
async def groups_refresh_cb(_, q: types.CallbackQuery):
    if not q.from_user or not await is_sudo(q.from_user.id):
        await q.answer("Staff only.", show_alert=True)
        return
    await q.answer("Refreshing…")
    if not q.message:
        return
    rows = await _do_refresh()
    try:
        await q.message.edit_text(_summary_text(rows),
                                  parse_mode=enums.ParseMode.HTML,
                                  reply_markup=_groups_keyboard())
    except Exception:
        pass


# ---- /ginfo --------------------------------------------------------------

async def _render_ginfo_card(cid: int) -> tuple[str | None, str | None]:
    try:
        chat = await app.get_chat(cid)
        me = await app.get_me()
        member = await app.get_chat_member(cid, me.id)
    except Exception as exc:
        return None, (
            f"Error: could not read that group: "
            f"<code>{html.escape(str(exc)[:200])}</code>"
        )
    if chat is None:
        return None, "Error: could not read that group (no data)."
    if member.status == enums.ChatMemberStatus.OWNER:
        status_line = f"{emojis.CROWN}  <b>ʀᴏʟᴇ :</b> ᴏᴡɴᴇʀ"
    elif member.status == enums.ChatMemberStatus.ADMINISTRATOR:
        status_line = f"{emojis.SHIELD}  <b>ʀᴏʟᴇ :</b> ᴀᴅᴍɪɴɪsᴛʀᴀᴛᴏʀ"
    else:
        status_line = f"{emojis.USER}  <b>ʀᴏʟᴇ :</b> ᴍᴇᴍʙᴇʀ"
    rights = _rights_of(member)
    rlines = [
        f"{emojis.CHECK if rights.get(attr) else emojis.CROSS}  <code>{label}</code>"
        for attr, _, label in _RIGHTS
    ]
    uname = f"@{chat.username}" if getattr(chat, "username", None) else "private"
    members = getattr(chat, "members_count", None)
    id_line = f"{emojis.ID}  <code>{cid}</code> · {uname}"
    if members:
        id_line += f" · <code>{members:,}</code> ᴍᴇᴍʙᴇʀs"
    text = "\n".join([
        f"{emojis.USERS}  <b>{html.escape(chat.title or str(cid))}</b>",
        id_line,
        status_line,
        "",
        "<blockquote>" + "\n".join(rlines) + "</blockquote>",
    ])
    desc = (getattr(chat, "description", None) or "").strip()
    if desc:
        text += f"\n\n{emojis.NOTES}  <i>{html.escape(desc[:200])}</i>"
    return text, None


def _ginfo_kb(cid: int) -> types.InlineKeyboardMarkup:
    return ikm([[
        ikb(" Refresh", callback_data=f"gh:ginfo:{cid}", style=enums.ButtonStyle.PRIMARY, icon_custom_emoji_id=EMOJI_IDS["replay"]),
        ikb(" Close", callback_data="gh:close", style=enums.ButtonStyle.DANGER, icon_custom_emoji_id=EMOJI_IDS["cross"]),
    ]])


@app.on_message(filters.command("ginfo", prefixes=PRE))
async def ginfo(_, m: types.Message):
    """Full card for one group: info + the bot's exact rights there."""
    if not m.from_user or not await is_sudo(m.from_user.id):
        return
    if len(m.command) < 2:
        await _reply(m, "Usage: <code>/ginfo &lt;chat_id&gt;</code> "
                        "— see /groups for the ids.")
        return
    try:
        cid = int(m.command[1])
    except ValueError:
        await _reply(m, "Error: give the numeric chat id (see /groups).")
        return
    text, err = await _render_ginfo_card(cid)
    if err or not text:
        await _reply(m, err or "Error: could not read that group.")
        return
    await _reply(m, text, reply_markup=_ginfo_kb(cid))


@app.on_callback_query(filters.regex(r"^gh:ginfo:(-?\d+)$"))
async def ginfo_refresh_cb(_, q: types.CallbackQuery):
    if not q.from_user or not await is_sudo(q.from_user.id):
        return await q.answer("Owner or sudo only.", show_alert=True)
    cid = int((q.data or "").split(":")[-1])
    text, err = await _render_ginfo_card(cid)
    if err or not text:
        return await q.answer("Could not refresh group info.", show_alert=True)
    try:
        await q.message.edit_text(text, parse_mode=enums.ParseMode.HTML, reply_markup=_ginfo_kb(cid))
    except MessageNotModified:
        pass
    except Exception:
        return await q.answer("Could not update card.", show_alert=True)
    await q.answer("Refreshed live!")


# ---- /gsay ---------------------------------------------------------------

@app.on_message(filters.command("gsay", prefixes=PRE))
async def gsay(_, m: types.Message):
    """Post into one known group as the bot."""
    if not _is_owner(m):
        return
    if len(m.command) < 2:
        await _reply(m, "Usage: <code>/gsay &lt;chat_id&gt; &lt;text&gt;</code> "
                        "— or reply to any message with "
                        "<code>/gsay &lt;chat_id&gt;</code> to copy it there. "
                        "Use /groups to see the ids.")
        return
    try:
        cid = int(m.command[1])
    except ValueError:
        await _reply(m, "Error: first word must be the numeric chat id (see /groups).")
        return
    try:
        if m.reply_to_message:
            await m.reply_to_message.copy(cid)
        else:
            text = " ".join(m.command[2:]).strip()
            if not text:
                await _reply(m, "Usage: give text after the chat id, or reply to a message.")
                return
            await app.send_message(cid, text, parse_mode=enums.ParseMode.HTML)
        await _reply(m, f"Success: posted to <code>{cid}</code>.")
    except Exception as exc:
        await _reply(m, f"Error: could not post there: "
                        f"<code>{html.escape(str(exc)[:200])}</code>")


# ---- /gban & /gunban (this user in every group) --------------------------

async def _gact(m: types.Message, ban: bool):
    user = await resolve_user(m)
    if not user:
        await _reply(m, "Usage: reply to a user or give an @username/id.")
        return
    if user.id == config.OWNER_ID or user.is_bot:
        await _reply(m, "Error: cannot do that to this user.")
        return
    reason = " ".join(
        m.command[1:] if m.reply_to_message else m.command[2:]
    ).strip()
    chats = list((await db.get(_CHATS_KEY, {})).items())  # snapshot live dict
    verb = "Banning" if ban else "Unbanning"
    status = await _reply(m, f"{verb} in {len(chats)} known groups…")
    done = skipped = 0
    for cid_s, rec in chats:
        if not rec.get("admin"):
            skipped += 1
            continue
        cid = int(cid_s)

        async def _act():
            if ban:
                await app.ban_chat_member(cid, user.id)
            else:
                await app.unban_chat_member(cid, user.id)

        try:
            await _act()
            done += 1
        except FloodWait as fw:
            wait = int(fw.value)
            if wait > _MAX_FLOOD_WAIT:
                skipped += len(chats) - done - skipped  # report rest as skipped
                break  # honor the limit instead of retrying early
            await asyncio.sleep(wait)
            try:
                await _act()
                done += 1
            except Exception:
                skipped += 1
        except Exception:
            skipped += 1  # user not there / rights missing — fine
        await asyncio.sleep(0.1)
    who = mention(user.id, html.escape(user.first_name or "user"))
    reason_line = f"\n{emojis.PIN}  <b>ʀᴇᴀsᴏɴ :</b> {html.escape(reason)}" if reason else ""
    done_word = "ɢʟᴏʙᴀʟ-ʙᴀɴɴᴇᴅ" if ban else "ɢʟᴏʙᴀʟ-ᴜɴʙᴀɴɴᴇᴅ"
    lead = emojis.SWORD if ban else emojis.CHECK
    await status.edit_text(
        f"{lead}  <b>{done_word}</b> {who}\n"
        f"<blockquote>{emojis.STATS}  <b>{done}</b> ɢʀᴏᴜᴘs ᴜᴘᴅᴀᴛᴇᴅ · "
        f"<code>{skipped}</code> sᴋɪᴘᴘᴇᴅ{reason_line}</blockquote>",
        parse_mode=enums.ParseMode.HTML,
    )


@app.on_message(filters.command("gban", prefixes=PRE))
async def gban(_, m: types.Message):
    if not _is_owner(m):
        return
    await _gact(m, ban=True)


@app.on_message(filters.command("gunban", prefixes=PRE))
async def gunban(_, m: types.Message):
    if not _is_owner(m):
        return
    await _gact(m, ban=False)
