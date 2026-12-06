"""Unified interactive /settings hub & inside-keeping feature controls.

Covers both group chats (admins) and PM (when connected via /connect):
- Welcome & Goodbye toggles
- CAPTCHA enable/mode/rules/kick controls
- Antiflood & Anti-Raid threshold/mode/clear controls
- Shield master, AI scan mode, media lock & piracy filter
- Warns policy & Edit Guardian status
- Night Mode & Cleanup / Reports / Admin toggles
- Shortcuts into Locks, Link Deleter, Join Requests & Approve Settings
"""

import html
import logging

from pyrogram import enums, filters, types
from pyrogram.errors import MessageNotModified

from ghelp import app, emojis
from ghelp.database import db
from ghelp.emojis import EMOJI_IDS
from ghelp.helpers import has_right, ikb, ikm, is_admin, is_owner, require_admin

logger = logging.getLogger(__name__)
PRE = ["/", "?", "!", "."]


async def _target_chat_id(chat: types.Chat, user_id: int) -> tuple[int | None, str]:
    """Resolve (chat_id, title) from a group or PM /connect session."""
    if chat.type in (enums.ChatType.GROUP, enums.ChatType.SUPERGROUP):
        return chat.id, str(chat.title or chat.id)
    try:
        from ghelp.plugins.connect import _get_conn, _title
        cid = await _get_conn(user_id)
        if not cid:
            return None, ""
        return int(cid), await _title(int(cid))
    except Exception:
        return None, ""


async def _can_touch_panel(chat_id: int, user_id: int, panel: str) -> tuple[bool, str]:
    """Enforce the exact admin/owner permissions required for each feature panel."""
    if not await is_admin(chat_id, user_id):
        return False, "Only group admins can change group settings."
    if panel in ("captcha", "flood", "shield", "night"):
        if not await has_right(chat_id, user_id, "can_restrict_members"):
            return False, "You need the Ban users admin right."
    elif panel in ("warns", "editguard"):
        if not await is_owner(chat_id, user_id):
            return False, "Only the group owner can change this policy."
    elif panel == "locks":
        if not await has_right(chat_id, user_id, "can_delete_messages"):
            return False, "You need the Delete messages admin right."
    elif panel in ("welcome", "clean"):
        if not await has_right(chat_id, user_id, "can_change_info"):
            return False, "You need the Change group info admin right."
    return True, ""


def _onoff(val) -> str:
    return f"{emojis.CHECK} ON" if val else f"{emojis.CROSS} OFF"


def _btn_state(label: str, active: bool, cb: str, icon_key: str) -> types.InlineKeyboardButton:
    return ikb(
        f" {label}: {'ON' if active else 'OFF'}",
        callback_data=cb,
        style=enums.ButtonStyle.SUCCESS if active else enums.ButtonStyle.PRIMARY,
        icon_custom_emoji_id=EMOJI_IDS[icon_key],
    )


def _nav_row(*, back_to_main: bool = True) -> list[types.InlineKeyboardButton]:
    row = []
    if back_to_main:
        row.append(ikb(
            " Settings",
            callback_data="gh:cfg:main",
            style=enums.ButtonStyle.PRIMARY,
            icon_custom_emoji_id=EMOJI_IDS["protect_back"],
        ))
    row.append(ikb(
        " Close",
        callback_data="gh:close",
        style=enums.ButtonStyle.DANGER,
        icon_custom_emoji_id=EMOJI_IDS["cross"],
    ))
    return row


def _render_main(title: str, cfg: dict) -> tuple[str, types.InlineKeyboardMarkup]:
    locked_cnt = len(cfg.get("locks") or [])
    text = (
        f"{emojis.GEAR}  <b>{html.escape(title)} · ɢʀᴏᴜᴘ sᴇᴛᴛɪɴɢs</b>\n"
        f"{emojis.SPARKLES}  <i>ʟɪᴠᴇ ᴄᴏɴғɪɢᴜʀᴀᴛɪᴏɴ &amp; ɪɴsɪᴅᴇ-ᴋᴇᴇᴘɪɴɢ ᴄᴏɴᴛʀᴏʟs</i>\n\n"
        f"<blockquote expandable>"
        f"{emojis.SPARKLES}  <b>ᴡᴇʟᴄᴏᴍᴇ :</b> {_onoff(cfg.get('welcome_on'))}  ·  "
        f"<b>ɢᴏᴏᴅʙʏᴇ :</b> {_onoff(cfg.get('goodbye_on'))}\n"
        f"{emojis.BOT}  <b>ᴄᴀᴘᴛᴄʜᴀ :</b> {_onoff(cfg.get('captcha_on'))} "
        f"(<code>{html.escape(str(cfg.get('captcha_mode', 'button')))}</code>)\n"
        f"{emojis.LIGHTNING}  <b>ᴀɴᴛɪғʟᴏᴏᴅ :</b> {_onoff(cfg.get('flood_on'))} "
        f"(<code>{int(cfg.get('flood_limit', 5))}</code> msgs · "
        f"<b>ʀᴀɪᴅ :</b> {_onoff(cfg.get('raid_on', True))})\n"
        f"{emojis.SHIELD}  <b>sʜɪᴇʟᴅ :</b> {_onoff(cfg.get('shield_on'))} "
        f"(<code>{html.escape(str(cfg.get('shield_scan', 'new')))}</code>)\n"
        f"{emojis.LOCK}  <b>ʟᴏᴄᴋs :</b> <code>{locked_cnt}</code>  ·  "
        f"<b>ʟɪɴᴋ ᴅᴇʟᴇᴛᴇʀ :</b> {_onoff(cfg.get('linkdel_on'))}\n"
        f"{emojis.ALERT}  <b>ᴡᴀʀɴs :</b> <code>{int(cfg.get('warn_limit', 3))}</code> → "
        f"<code>{html.escape(str(cfg.get('warn_action', 'mute')))}</code>\n"
        f"{emojis.WARNING}  <b>ᴇᴅɪᴛ ɢᴜᴀʀᴅ :</b> {_onoff(cfg.get('editguard_on'))}  ·  "
        f"<b>ɴɪɢʜᴛ ᴍᴏᴅᴇ :</b> {_onoff(cfg.get('night_on'))}\n"
        f"{emojis.BELL}  <b>ʀᴇᴘᴏʀᴛs :</b> {_onoff(cfg.get('reports', True))}  ·  "
        f"<b>ᴊᴏɪɴ ʀᴇǫᴜᴇsᴛs :</b> <code>{html.escape(str(cfg.get('join_request_mode', 'off')))}</code>"
        f"</blockquote>\n\n"
        f"{emojis.LEAF}  <b>ᴛᴀᴘ ᴀɴʏ ᴘᴀɴᴇʟ ʙᴇʟᴏᴡ ᴛᴏ ᴛᴏɢɢʟᴇ ᴏʀ ᴄᴜsᴛᴏᴍɪᴢᴇ</b>"
    )
    kb = ikm([
        [
            ikb(" Welcome", callback_data="gh:cfg:welcome", style=enums.ButtonStyle.PRIMARY, icon_custom_emoji_id=EMOJI_IDS["sparkles"]),
            ikb(" CAPTCHA", callback_data="gh:cfg:captcha", style=enums.ButtonStyle.PRIMARY, icon_custom_emoji_id=EMOJI_IDS["bot"]),
        ],
        [
            ikb(" Antiflood", callback_data="gh:cfg:flood", style=enums.ButtonStyle.PRIMARY, icon_custom_emoji_id=EMOJI_IDS["lightning"]),
            ikb(" Shield", callback_data="gh:cfg:shield", style=enums.ButtonStyle.PRIMARY, icon_custom_emoji_id=EMOJI_IDS["shield"]),
        ],
        [
            ikb(" Locks", callback_data="gh:cfg:locks", style=enums.ButtonStyle.SUCCESS if locked_cnt else enums.ButtonStyle.PRIMARY, icon_custom_emoji_id=EMOJI_IDS["lock"]),
            ikb(" Link Deleter", callback_data="gh:cfg:linkdel", style=enums.ButtonStyle.SUCCESS if cfg.get("linkdel_on") else enums.ButtonStyle.PRIMARY, icon_custom_emoji_id=EMOJI_IDS["tag"]),
        ],
        [
            ikb(" Warns Policy", callback_data="gh:cfg:warns", style=enums.ButtonStyle.PRIMARY, icon_custom_emoji_id=EMOJI_IDS["alert"]),
            ikb(" Edit Guard", callback_data="gh:cfg:editguard", style=enums.ButtonStyle.SUCCESS if cfg.get("editguard_on") else enums.ButtonStyle.PRIMARY, icon_custom_emoji_id=EMOJI_IDS["warning"]),
        ],
        [
            ikb(" Night Mode", callback_data="gh:cfg:night", style=enums.ButtonStyle.SUCCESS if cfg.get("night_on") else enums.ButtonStyle.PRIMARY, icon_custom_emoji_id=EMOJI_IDS["clock"]),
            ikb(" Cleanup & Misc", callback_data="gh:cfg:clean", style=enums.ButtonStyle.PRIMARY, icon_custom_emoji_id=EMOJI_IDS["trash"]),
        ],
        [
            ikb(" Join Requests", callback_data="gh:cfg:joinreq", style=enums.ButtonStyle.PRIMARY, icon_custom_emoji_id=EMOJI_IDS["door"]),
            ikb(" Approval Mode", callback_data="gh:cfg:approval", style=enums.ButtonStyle.SUCCESS if cfg.get("approval_on") else enums.ButtonStyle.PRIMARY, icon_custom_emoji_id=EMOJI_IDS["check"]),
        ],
        [
            ikb(" Refresh", callback_data="gh:cfg:main", style=enums.ButtonStyle.SUCCESS, icon_custom_emoji_id=EMOJI_IDS["replay"]),
            ikb(" Close", callback_data="gh:close", style=enums.ButtonStyle.DANGER, icon_custom_emoji_id=EMOJI_IDS["cross"]),
        ],
    ])
    return text, kb


def _render_welcome(title: str, cfg: dict) -> tuple[str, types.InlineKeyboardMarkup]:
    won = bool(cfg.get("welcome_on"))
    gon = bool(cfg.get("goodbye_on"))
    cw = bool(cfg.get("clean_welcome"))
    cg = bool(cfg.get("cleangoodbye"))
    text = (
        f"{emojis.SPARKLES}  <b>{html.escape(title)} · ᴡᴇʟᴄᴏᴍᴇ &amp; ɢᴏᴏᴅʙʏᴇ</b>\n\n"
        f"<blockquote>"
        f"{emojis.USERS}  <b>ᴡᴇʟᴄᴏᴍᴇ :</b> {_onoff(won)}\n"
        f"{emojis.BELL}  <b>ɢᴏᴏᴅʙʏᴇ :</b> {_onoff(gon)}\n"
        f"{emojis.TRASH}  <b>ᴄʟᴇᴀɴ ᴡᴇʟᴄᴏᴍᴇ :</b> {_onoff(cw)}  ·  "
        f"<b>ᴄʟᴇᴀɴ ɢᴏᴏᴅʙʏᴇ :</b> {_onoff(cg)}\n\n"
        f"{emojis.NOTES}  <code>/setwelcome &lt;text&gt;</code> · <code>/welcome preview</code> · <code>/resetwelcome</code>"
        f"</blockquote>"
    )
    kb = ikm([
        [
            _btn_state("Welcome", won, "gh:cfg:tog:welcome:welcome_on", "sparkles"),
            _btn_state("Goodbye", gon, "gh:cfg:tog:welcome:goodbye_on", "bell"),
        ],
        [
            _btn_state("Clean Welcome", cw, "gh:cfg:tog:welcome:clean_welcome", "trash"),
            _btn_state("Clean Goodbye", cg, "gh:cfg:tog:welcome:cleangoodbye", "trash"),
        ],
        _nav_row(),
    ])
    return text, kb


def _render_captcha(title: str, cfg: dict) -> tuple[str, types.InlineKeyboardMarkup]:
    on = bool(cfg.get("captcha_on"))
    mode = str(cfg.get("captcha_mode", "button"))
    rules = bool(cfg.get("captcha_rules"))
    kick = bool(cfg.get("captcha_kick"))
    won = bool(cfg.get("welcome_on"))
    text = (
        f"{emojis.BOT}  <b>{html.escape(title)} · ᴄᴀᴘᴛᴄʜᴀ sᴇᴛᴛɪɴɢs</b>\n\n"
        f"<blockquote>"
        f"{emojis.SHIELD}  <b>sᴛᴀᴛᴜs :</b> {_onoff(on)}\n"
        f"{emojis.GEAR}  <b>ᴍᴏᴅᴇ :</b> <code>{html.escape(mode)}</code>\n"
        f"{emojis.NOTES}  <b>ʀᴇǫᴜɪʀᴇ ʀᴜʟᴇs :</b> {_onoff(rules)}  ·  "
        f"<b>ᴋɪᴄᴋ ᴜɴsᴏʟᴠᴇᴅ :</b> {_onoff(kick)}\n"
        f"{emojis.CLOCK}  <b>ᴍᴜᴛᴇ ᴛɪᴍᴇᴏᴜᴛ :</b> <code>{int(cfg.get('captcha_mute_min', 5))}m</code>\n"
        + ("" if won else f"\n{emojis.ALERT}  <i>ᴇɴᴀʙʟᴇ ᴡᴇʟᴄᴏᴍᴇ ᴍᴇssᴀɢᴇs ғɪʀsᴛ ʙᴇғᴏʀᴇ ᴛᴜʀɴɪɴɢ ᴄᴀᴘᴛᴄʜᴀ ᴏɴ.</i>")
        + "</blockquote>"
    )
    mode_row = [
        ikb(
            f" {m.title()}",
            callback_data=f"gh:cfg:set:captcha:captcha_mode:{m}",
            style=enums.ButtonStyle.SUCCESS if mode == m else enums.ButtonStyle.PRIMARY,
            icon_custom_emoji_id=EMOJI_IDS["check"] if mode == m else EMOJI_IDS["gear"],
        )
        for m in ("button", "math", "text", "text2")
    ]
    kb = ikm([
        [_btn_state("CAPTCHA", on, "gh:cfg:cap_toggle", "bot")],
        mode_row,
        [
            _btn_state("Require Rules", rules, "gh:cfg:tog:captcha:captcha_rules", "notes"),
            _btn_state("Kick Unsolved", kick, "gh:cfg:tog:captcha:captcha_kick", "sword"),
        ],
        _nav_row(),
    ])
    return text, kb


def _render_flood(title: str, cfg: dict) -> tuple[str, types.InlineKeyboardMarkup]:
    on = bool(cfg.get("flood_on"))
    limit = int(cfg.get("flood_limit", 5))
    clear = bool(cfg.get("flood_clear"))
    action = str(cfg.get("flood_action", "mute"))
    raid = bool(cfg.get("raid_on", True))
    text = (
        f"{emojis.LIGHTNING}  <b>{html.escape(title)} · ᴀɴᴛɪғʟᴏᴏᴅ &amp; ᴀɴᴛɪʀᴀɪᴅ</b>\n\n"
        f"<blockquote>"
        f"{emojis.SHIELD}  <b>ᴀɴᴛɪғʟᴏᴏᴅ :</b> {_onoff(on)}\n"
        f"{emojis.STATS}  <b>ʟɪᴍɪᴛ :</b> <code>{limit}</code> msgs / <code>{int(cfg.get('flood_window', 10))}s</code>\n"
        f"{emojis.SWORD}  <b>ᴀᴄᴛɪᴏɴ :</b> <code>{html.escape(action)}</code>  ·  "
        f"<b>ᴄʟᴇᴀʀ ᴍsɢs :</b> {_onoff(clear)}\n"
        f"{emojis.ALERT}  <b>ᴀᴜᴛᴏ ᴀɴᴛɪ-ʀᴀɪᴅ :</b> {_onoff(raid)}"
        f"</blockquote>"
    )
    limits = [
        ikb(
            f" {n} msgs",
            callback_data=f"gh:cfg:setint:flood:flood_limit:{n}",
            style=enums.ButtonStyle.SUCCESS if limit == n else enums.ButtonStyle.PRIMARY,
        )
        for n in (3, 5, 8, 12)
    ]
    actions = [
        ikb(
            f" {a.title()}",
            callback_data=f"gh:cfg:set:flood:flood_action:{a}",
            style=enums.ButtonStyle.SUCCESS if action == a else enums.ButtonStyle.PRIMARY,
        )
        for a in ("mute", "kick", "ban")
    ]
    kb = ikm([
        [
            _btn_state("Antiflood", on, "gh:cfg:tog:flood:flood_on", "lightning"),
            _btn_state("Auto AntiRaid", raid, "gh:cfg:tog:flood:raid_on", "shield"),
        ],
        limits,
        actions,
        [_btn_state("Clear Flood Msgs", clear, "gh:cfg:tog:flood:flood_clear", "trash")],
        _nav_row(),
    ])
    return text, kb


def _render_shield(title: str, cfg: dict) -> tuple[str, types.InlineKeyboardMarkup]:
    on = bool(cfg.get("shield_on"))
    scan = str(cfg.get("shield_scan", "new"))
    mlock = bool(cfg.get("shield_media_lock"))
    copy = bool(cfg.get("shield_copyright"))
    text = (
        f"{emojis.SHIELD}  <b>{html.escape(title)} · sʜɪᴇʟᴅ ᴘʀᴏᴛᴇᴄᴛɪᴏɴ</b>\n\n"
        f"<blockquote>"
        f"{emojis.SHIELD}  <b>ᴍᴀsᴛᴇʀ sᴡɪᴛᴄʜ :</b> {_onoff(on)}\n"
        f"{emojis.SEARCH}  <b>ᴀɪ ᴍᴇᴅɪᴀ sᴄᴀɴ :</b> <code>{html.escape(scan)}</code> "
        f"(ɴᴇᴡ = <code>{int(cfg.get('shield_new_h', 24))}h</code>)\n"
        f"{emojis.LOCK}  <b>ɴᴇᴡ-ᴍᴇᴍʙᴇʀ ᴍᴇᴅɪᴀ ʟᴏᴄᴋ :</b> {_onoff(mlock)}\n"
        f"{emojis.TAG}  <b>ᴘɪʀᴀᴄʏ-ʟɪɴᴋ ғɪʟᴛᴇʀ :</b> {_onoff(copy)}\n"
        f"{emojis.PIN}  <b>ʙᴀɴɴᴇᴅ ᴘᴀᴄᴋs :</b> <code>{len(cfg.get('shield_packs') or [])}</code> · "
        f"<b>ʙᴀᴅ ᴡᴏʀᴅs :</b> <code>{len(cfg.get('shield_badwords') or [])}</code>"
        f"</blockquote>"
    )
    scans = [
        ikb(
            f" Scan: {s}",
            callback_data=f"gh:cfg:set:shield:shield_scan:{s}",
            style=enums.ButtonStyle.SUCCESS if scan == s else enums.ButtonStyle.PRIMARY,
        )
        for s in ("new", "all", "off")
    ]
    kb = ikm([
        [_btn_state("Shield", on, "gh:cfg:tog:shield:shield_on", "shield")],
        scans,
        [
            _btn_state("New Media Lock", mlock, "gh:cfg:tog:shield:shield_media_lock", "lock"),
            _btn_state("Piracy Filter", copy, "gh:cfg:tog:shield:shield_copyright", "tag"),
        ],
        _nav_row(),
    ])
    return text, kb


def _render_warns(title: str, cfg: dict) -> tuple[str, types.InlineKeyboardMarkup]:
    limit = int(cfg.get("warn_limit", 3))
    action = str(cfg.get("warn_action", "mute"))
    wtime = int(cfg.get("warn_time", 86400)) // 3600
    ld_on = bool(cfg.get("linkdel_on"))
    text = (
        f"{emojis.ALERT}  <b>{html.escape(title)} · ᴡᴀʀɴɪɴɢs ᴘᴏʟɪᴄʏ</b>\n\n"
        f"<blockquote>"
        f"{emojis.STATS}  <b>ᴡᴀʀɴ ʟɪᴍɪᴛ :</b> <code>{limit}</code>\n"
        f"{emojis.SWORD}  <b>ᴀᴄᴛɪᴏɴ ᴀᴛ ʟɪᴍɪᴛ :</b> <code>{html.escape(action)}</code>\n"
        f"{emojis.CLOCK}  <b>ᴍᴜᴛᴇ ʟᴇɴɢᴛʜ :</b> <code>{wtime}h</code>\n"
        + (f"\n{emojis.TAG}  <i>ʟɪɴᴋ ᴅᴇʟᴇᴛᴇʀ ɪs ᴏɴ: ʟɪᴍɪᴛ &amp; ᴀᴄᴛɪᴏɴ sᴛᴀʏ ʟᴏᴄᴋᴇᴅ ᴀᴛ 3 / ᴍᴜᴛᴇ.</i>" if ld_on else "")
        + "</blockquote>"
    )
    limits = [
        ikb(
            f" Limit: {n}",
            callback_data=f"gh:cfg:warnlim:{n}",
            style=enums.ButtonStyle.SUCCESS if limit == n else enums.ButtonStyle.PRIMARY,
        )
        for n in (2, 3, 5, 7)
    ]
    actions = [
        ikb(
            f" {a.title()}",
            callback_data=f"gh:cfg:warnact:{a}",
            style=enums.ButtonStyle.SUCCESS if action == a else enums.ButtonStyle.PRIMARY,
        )
        for a in ("mute", "kick", "ban")
    ]
    kb = ikm([limits, actions, _nav_row()])
    return text, kb


def _render_editguard(title: str, cfg: dict) -> tuple[str, types.InlineKeyboardMarkup]:
    on = bool(cfg.get("editguard_on"))
    adm = bool(cfg.get("editguard_admin"))
    win = int(cfg.get("editguard_window", 60))
    text = (
        f"{emojis.WARNING}  <b>{html.escape(title)} · ᴇᴅɪᴛ ɢᴜᴀʀᴅɪᴀɴ</b>\n\n"
        f"<blockquote>"
        f"{emojis.SHIELD}  <b>sᴛᴀᴛᴜs :</b> {_onoff(on)}\n"
        f"{emojis.CROWN}  <b>ᴄᴏᴠᴇʀ ᴀᴅᴍɪɴs :</b> {_onoff(adm)}\n"
        f"{emojis.CLOCK}  <b>ᴅᴇʟᴇᴛᴇ ᴅᴇʟᴀʏ :</b> <code>{win}s</code>\n\n"
        f"{emojis.NOTES}  ᴜsᴇ <code>/editguard on|off</code> (ᴄᴏɴғɪʀᴍs ᴀᴅᴍɪɴ ᴄᴏᴠᴇʀᴀɢᴇ) "
        f"ᴏʀ <code>/editguard time 60</code>."
        f"</blockquote>"
    )
    btns = []
    if on:
        btns.append([
            ikb(" Disable Edit Guard", callback_data="gh:cfg:egoff", style=enums.ButtonStyle.DANGER, icon_custom_emoji_id=EMOJI_IDS["cross"]),
            _btn_state("Cover Admins", adm, "gh:cfg:tog:editguard:editguard_admin", "crown"),
        ])
    else:
        btns.append([
            ikb(
                " Turn ON via /editguard on",
                callback_data="gh:cfg:egon_hint",
                style=enums.ButtonStyle.PRIMARY,
                icon_custom_emoji_id=EMOJI_IDS["shield"],
            )
        ])
    btns.append(_nav_row())
    return text, ikm(btns)


def _render_night(title: str, cfg: dict) -> tuple[str, types.InlineKeyboardMarkup]:
    on = bool(cfg.get("night_on"))
    closed = bool(cfg.get("night_closed"))
    start = str(cfg.get("night_start", "23:00"))
    end = str(cfg.get("night_end", "06:00"))
    text = (
        f"{emojis.CLOCK}  <b>{html.escape(title)} · ɴɪɢʜᴛ ᴍᴏᴅᴇ</b>\n\n"
        f"<blockquote>"
        f"{emojis.SHIELD}  <b>sᴛᴀᴛᴜs :</b> {_onoff(on)}"
        + (" (ᴄᴜʀʀᴇɴᴛʟʏ ᴄʟᴏsᴇᴅ)" if closed else "")
        + f"\n{emojis.DURATION}  <b>ᴡɪɴᴅᴏᴡ :</b> <code>{html.escape(start)}</code> – <code>{html.escape(end)}</code> (IST)\n\n"
        f"{emojis.NOTES}  ᴄᴜsᴛᴏᴍ ʜᴏᴜʀs: <code>/setnighttime 23:00 06:00</code>"
        f"</blockquote>"
    )
    kb = ikm([
        [_btn_state("Night Mode", on, "gh:cfg:night_toggle", "clock")],
        _nav_row(),
    ])
    return text, kb


def _render_clean(title: str, cfg: dict) -> tuple[str, types.InlineKeyboardMarkup]:
    rep = bool(cfg.get("reports", True))
    cs = bool(cfg.get("cleanservice_on"))
    ae = bool(cfg.get("adminerror", True))
    aa = bool(cfg.get("anonadmin"))
    af = bool(cfg.get("antiforward"))
    pr = bool(cfg.get("privaterules"))
    pn = bool(cfg.get("privatenotes"))
    text = (
        f"{emojis.TRASH}  <b>{html.escape(title)} · ᴄʟᴇᴀɴᴜᴘ &amp; ᴍɪsᴄ</b>\n\n"
        f"<blockquote>"
        f"{emojis.BELL}  <b>ʀᴇᴘᴏʀᴛs (@admin) :</b> {_onoff(rep)}  ·  "
        f"<b>ᴄʟᴇᴀɴ sᴇʀᴠɪᴄᴇ :</b> {_onoff(cs)}\n"
        f"{emojis.ALERT}  <b>ᴀᴅᴍɪɴ ᴇʀʀᴏʀs :</b> {_onoff(ae)}  ·  "
        f"<b>ᴀɴᴏɴ ᴀᴅᴍɪɴ :</b> {_onoff(aa)}\n"
        f"{emojis.SHIELD}  <b>ᴀɴᴛɪ-ғᴏʀᴡᴀʀᴅ :</b> {_onoff(af)}\n"
        f"{emojis.NOTES}  <b>ᴘʀɪᴠᴀᴛᴇ ʀᴜʟᴇs / ɴᴏᴛᴇs :</b> {_onoff(pr)} / {_onoff(pn)}"
        f"</blockquote>"
    )
    kb = ikm([
        [
            _btn_state("Reports", rep, "gh:cfg:tog:clean:reports", "bell"),
            _btn_state("Clean Service", cs, "gh:cfg:tog:clean:cleanservice_on", "trash"),
        ],
        [
            _btn_state("Admin Error", ae, "gh:cfg:tog:clean:adminerror", "alert"),
            _btn_state("Anon Admin", aa, "gh:cfg:tog:clean:anonadmin", "user"),
        ],
        [
            _btn_state("Anti-Forward", af, "gh:cfg:tog:clean:antiforward", "shield"),
            _btn_state("Private Rules", pr, "gh:cfg:tog:clean:privaterules", "notes"),
        ],
        [_btn_state("Private Notes", pn, "gh:cfg:tog:clean:privatenotes", "pin")],
        _nav_row(),
    ])
    return text, kb


async def render_panel(chat_id: int, title: str, panel: str) -> tuple[str, types.InlineKeyboardMarkup]:
    cfg = await db.get_chat(chat_id)
    renderers = {
        "main": _render_main,
        "welcome": _render_welcome,
        "captcha": _render_captcha,
        "flood": _render_flood,
        "shield": _render_shield,
        "warns": _render_warns,
        "editguard": _render_editguard,
        "night": _render_night,
        "clean": _render_clean,
    }
    fn = renderers.get(panel, _render_main)
    return fn(title, cfg)


async def send_panel(m: types.Message, panel: str = "main") -> None:
    """Open an interactive settings panel directly from bare module commands."""
    if not m.from_user:
        return
    cid, title = await _target_chat_id(m.chat, m.from_user.id)
    if cid is None:
        await m.reply_text(
            f"{emojis.PIN}  <b>No group connected.</b>\n"
            f"Run <code>/connect &lt;chat_id&gt;</code> in PM or use <code>/settings</code> inside your group.",
            parse_mode=enums.ParseMode.HTML,
        )
        return
    text, kb = await render_panel(cid, title, panel)
    await m.reply_text(text, parse_mode=enums.ParseMode.HTML, reply_markup=kb)


@app.on_message(filters.command(["settings", "cfg"], prefixes=PRE) & (filters.group | filters.private))
async def settings_command(_, m: types.Message) -> None:
    if not m.from_user:
        return
    if m.chat.type in (enums.ChatType.GROUP, enums.ChatType.SUPERGROUP):
        if not await require_admin(m):
            return
    cid, title = await _target_chat_id(m.chat, m.from_user.id)
    if cid is None:
        await m.reply_text(
            f"{emojis.GEAR}  <b>ɢʀᴏᴜᴘ sᴇᴛᴛɪɴɢs</b>\n\n"
            f"<blockquote>{emojis.PIN}  Run <code>/settings</code> inside a group, or connect a group first with <code>/connect &lt;chat_id&gt;</code> in PM.</blockquote>",
            parse_mode=enums.ParseMode.HTML,
        )
        return
    if m.chat.type == enums.ChatType.PRIVATE and not await is_admin(cid, m.from_user.id):
        await m.reply_text(f"{emojis.ALERT}  You're no longer an admin of that group.", parse_mode=enums.ParseMode.HTML)
        return
    text, kb = await render_panel(cid, title, "main")
    await m.reply_text(text, parse_mode=enums.ParseMode.HTML, reply_markup=kb)


async def _edit_safe(q: types.CallbackQuery, text: str, kb: types.InlineKeyboardMarkup) -> None:
    try:
        await q.message.edit_text(text, parse_mode=enums.ParseMode.HTML, reply_markup=kb)
    except MessageNotModified:
        pass


@app.on_callback_query(filters.regex(r"^gh:cfg:"))
async def settings_callback(_, q: types.CallbackQuery) -> None:
    if not q.from_user or not q.message:
        return
    uid = q.from_user.id
    cid, title = await _target_chat_id(q.message.chat, uid)
    if cid is None:
        await q.answer("No active group connection — use /connect in PM.", show_alert=True)
        return

    action = (q.data or "").removeprefix("gh:cfg:")
    parts = action.split(":")
    head = parts[0]

    # Delegate shortcuts cleanly
    if head == "locks":
        ok, err = await _can_touch_panel(cid, uid, "locks")
        if not ok:
            return await q.answer(err, show_alert=True)
        from ghelp.plugins.locks import render_locks_panel
        cfg = await db.get_chat(cid)
        text, kb = render_locks_panel(title, cfg, page=0, back_cb="gh:cfg:main")
        await _edit_safe(q, text, kb)
        return await q.answer()

    if head == "linkdel":
        if not await is_owner(cid, uid):
            return await q.answer("Group owner only.", show_alert=True)
        if q.message.chat.type == enums.ChatType.PRIVATE:
            return await q.answer("Open /linkdel inside the group to manage owner confirmations.", show_alert=True)
        from ghelp.plugins.linkdel import _panel as ld_panel
        text, kb = ld_panel(await db.get_chat(cid))
        await _edit_safe(q, text, kb)
        return await q.answer()

    if head == "joinreq":
        if not await has_right(cid, uid, "can_invite_users"):
            return await q.answer("You need the Invite users admin right.", show_alert=True)
        if q.message.chat.type == enums.ChatType.PRIVATE:
            return await q.answer("Open /autorequest inside the group to manage join requests.", show_alert=True)
        from ghelp.plugins.join_requests import _panel as jr_panel
        from ghelp import join_requests as jr_service
        text, kb = jr_panel(await jr_service.settings(cid))
        await _edit_safe(q, text, kb)
        return await q.answer()

    if head == "approval":
        if not await has_right(cid, uid, "can_restrict_members"):
            return await q.answer("You need the Ban users admin right.", show_alert=True)
        cfg = await db.get_chat(cid)
        cur = bool(cfg.get("approval_on"))
        if not cur and cfg.get("captcha_on"):
            await db.update_chat(cid, approval_on=True, captcha_on=False)
            await q.answer("Approval ON (CAPTCHA turned OFF)", show_alert=True)
        else:
            await db.update_chat(cid, approval_on=not cur)
            await q.answer(f"Approval: {'ON' if not cur else 'OFF'}")
        text, kb = await render_panel(cid, title, "main")
        return await _edit_safe(q, text, kb)

    # Navigation to panel
    if head in ("main", "welcome", "captcha", "flood", "shield", "warns", "editguard", "night", "clean"):
        ok, err = await _can_touch_panel(cid, uid, head)
        if not ok:
            return await q.answer(err, show_alert=True)
        text, kb = await render_panel(cid, title, head)
        await _edit_safe(q, text, kb)
        return await q.answer()

    # Boolean field toggle: gh:cfg:tog:<panel>:<field>
    if head == "tog" and len(parts) == 3:
        panel, field = parts[1], parts[2]
        allowed_fields = {
            ("welcome", "welcome_on"),
            ("welcome", "goodbye_on"),
            ("welcome", "clean_welcome"),
            ("welcome", "cleangoodbye"),
            ("captcha", "captcha_rules"),
            ("captcha", "captcha_kick"),
            ("flood", "flood_on"),
            ("flood", "raid_on"),
            ("flood", "flood_clear"),
            ("shield", "shield_on"),
            ("shield", "shield_media_lock"),
            ("shield", "shield_copyright"),
            ("editguard", "editguard_admin"),
            ("clean", "reports"),
            ("clean", "cleanservice_on"),
            ("clean", "adminerror"),
            ("clean", "anonadmin"),
            ("clean", "antiforward"),
            ("clean", "privaterules"),
            ("clean", "privatenotes"),
        }
        if (panel, field) not in allowed_fields:
            return await q.answer("Invalid setting.", show_alert=True)
        ok, err = await _can_touch_panel(cid, uid, panel)
        if not ok:
            return await q.answer(err, show_alert=True)
        cfg = await db.get_chat(cid)
        new_val = not bool(cfg.get(field))
        await db.update_chat(cid, **{field: new_val})
        text, kb = await render_panel(cid, title, panel)
        await _edit_safe(q, text, kb)
        return await q.answer(f"{'Enabled' if new_val else 'Disabled'}")

    # String field choice: gh:cfg:set:<panel>:<field>:<value>
    if head == "set" and len(parts) == 4:
        panel, field, val = parts[1], parts[2], parts[3]
        allowed_sets = {
            ("captcha", "captcha_mode"): {"button", "math", "text", "text2"},
            ("flood", "flood_action"): {"mute", "kick", "ban"},
            ("shield", "shield_scan"): {"new", "all", "off"},
        }
        if val not in allowed_sets.get((panel, field), ()):
            return await q.answer("Invalid option.", show_alert=True)
        ok, err = await _can_touch_panel(cid, uid, panel)
        if not ok:
            return await q.answer(err, show_alert=True)
        await db.update_chat(cid, **{field: val})
        text, kb = await render_panel(cid, title, panel)
        await _edit_safe(q, text, kb)
        return await q.answer(f"Set to {val}")

    # Integer choice: gh:cfg:setint:<panel>:<field>:<val>
    if head == "setint" and len(parts) == 4:
        panel, field, raw_val = parts[1], parts[2], parts[3]
        if (panel, field) != ("flood", "flood_limit") or not raw_val.isdigit():
            return await q.answer("Invalid value.", show_alert=True)
        val = int(raw_val)
        if not 2 <= val <= 50:
            return await q.answer("Out of range.", show_alert=True)
        ok, err = await _can_touch_panel(cid, uid, panel)
        if not ok:
            return await q.answer(err, show_alert=True)
        await db.update_chat(cid, flood_limit=val, flood_on=True, flood_timer_count=0)
        text, kb = await render_panel(cid, title, panel)
        await _edit_safe(q, text, kb)
        return await q.answer(f"Flood limit: {val}")

    # CAPTCHA master switch (respects welcome_on & approval_on exclusivity)
    if head == "cap_toggle":
        ok, err = await _can_touch_panel(cid, uid, "captcha")
        if not ok:
            return await q.answer(err, show_alert=True)
        cfg = await db.get_chat(cid)
        enabling = not bool(cfg.get("captcha_on"))
        if enabling and not cfg.get("welcome_on"):
            return await q.answer("Enable Welcome messages first before turning CAPTCHA ON.", show_alert=True)
        note = ""
        if enabling and cfg.get("approval_on"):
            from ghelp.plugins.captcha import _can_disable_approval
            if not await _can_disable_approval(cid, q.from_user):
                return await q.answer("Approval mode is ON — you need Ban users right to switch to CAPTCHA.", show_alert=True)
            await db.update_chat(cid, approval_on=False)
            note = " (Approval turned OFF)"
        await db.update_chat(cid, captcha_on=enabling)
        text, kb = await render_panel(cid, title, "captcha")
        await _edit_safe(q, text, kb)
        return await q.answer(f"CAPTCHA {'ON' if enabling else 'OFF'}{note}")

    # Warns policy (respects linkdel_on invariant)
    if head in ("warnlim", "warnact") and len(parts) == 2:
        ok, err = await _can_touch_panel(cid, uid, "warns")
        if not ok:
            return await q.answer(err, show_alert=True)
        cfg = await db.get_chat(cid)
        if head == "warnlim" and parts[1].isdigit():
            val = int(parts[1])
            if cfg.get("linkdel_on") and val != 3:
                return await q.answer("Link Deleter requires warn limit to stay 3.", show_alert=True)
            await db.update_chat(cid, warn_limit=val)
            text, kb = await render_panel(cid, title, "warns")
            await _edit_safe(q, text, kb)
            return await q.answer(f"Warn limit: {val}")
        if head == "warnact" and parts[1] in ("mute", "kick", "ban"):
            if cfg.get("linkdel_on") and parts[1] != "mute":
                return await q.answer("Link Deleter requires warn action to stay mute.", show_alert=True)
            await db.update_chat(cid, warn_action=parts[1])
            text, kb = await render_panel(cid, title, "warns")
            await _edit_safe(q, text, kb)
            return await q.answer(f"Warn action: {parts[1]}")

    # EditGuard safe disable / enable prompt hint
    if head == "egoff":
        ok, err = await _can_touch_panel(cid, uid, "editguard")
        if not ok:
            return await q.answer(err, show_alert=True)
        await db.update_chat(cid, editguard_on=False)
        text, kb = await render_panel(cid, title, "editguard")
        await _edit_safe(q, text, kb)
        return await q.answer("Edit Guardian disabled")

    if head == "egon_hint":
        return await q.answer("Send /editguard on in the group to confirm admin coverage safely.", show_alert=True)

    # Night Mode toggle (restores chat permissions if turned OFF while closed)
    if head == "night_toggle":
        ok, err = await _can_touch_panel(cid, uid, "night")
        if not ok:
            return await q.answer(err, show_alert=True)
        cfg = await db.get_chat(cid)
        enabling = not bool(cfg.get("night_on"))
        if not enabling and cfg.get("night_closed", False):
            try:
                from ghelp.plugins.night import _open_permissions
                await app.set_chat_permissions(cid, _open_permissions())
            except Exception:
                pass
            await db.update_chat(cid, night_on=False, night_closed=False)
        else:
            await db.update_chat(cid, night_on=enabling)
        text, kb = await render_panel(cid, title, "night")
        await _edit_safe(q, text, kb)
        return await q.answer(f"Night Mode {'ON' if enabling else 'OFF'}")
