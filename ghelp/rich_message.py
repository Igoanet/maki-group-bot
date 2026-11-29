"""Native Telegram Bot API Rich Messages for Maki Guard.

Matches Mikasa Music Bot's visual layout:
- Multipart local photo upload (attach://photo_file)
- Signature small-caps header + animated custom emojis
- Expandable blockquote showcase
- Native blue in-text buttons (Support Chat & Support Channel)
- Bordered 2-column command showcase table for /help
"""

from __future__ import annotations

import html
import json
import os
import re
import aiohttp
from pyrogram import types

from ghelp.config import config


def _tg_url(value: str | None, fallback: str) -> str:
    raw = (value or "").strip() or fallback
    if raw.startswith("http"):
        return raw
    return f"https://t.me/{raw.lstrip('@')}"


def _convert_markup(reply_markup):
    if not reply_markup:
        return None
    if hasattr(reply_markup, "inline_keyboard"):
        kb = []
        for row in reply_markup.inline_keyboard:
            r = []
            for b in row:
                item = {"text": b.text or "\u200b"}
                if b.url:
                    item["url"] = b.url
                elif b.callback_data:
                    item["callback_data"] = b.callback_data
                elif getattr(b, "copy_text", None):
                    item["copy_text"] = {"text": b.copy_text.text}
                if getattr(b, "icon_custom_emoji_id", None):
                    item["icon_custom_emoji_id"] = str(b.icon_custom_emoji_id)
                if getattr(b, "style", None):
                    item["style"] = getattr(b.style, "value", str(b.style).lower())
                r.append(item)
            kb.append(r)
        return {"inline_keyboard": kb}
    if isinstance(reply_markup, dict):
        return reply_markup
    return None


async def send_rich_message(
    chat_id: int | str,
    blocks: list[dict],
    reply_markup: types.InlineKeyboardMarkup | None = None,
    photo_path: str | None = None,
    message_effect_id: str | int | None = None,
) -> dict:
    if not config.BOT_TOKEN:
        return {"ok": False, "description": "BOT_TOKEN not configured"}
    url = f"https://api.telegram.org/bot{config.BOT_TOKEN}/sendRichMessage"
    markup = _convert_markup(reply_markup)

    pstr = str(photo_path) if photo_path else ""
    if pstr and os.path.exists(pstr) and os.path.getsize(pstr) > 0:
        with open(pstr, "rb") as pf:
            photo_bytes = pf.read()
        lower_p = pstr.lower()
        ctype = (
            "image/png"
            if lower_p.endswith(".png")
            else ("image/webp" if lower_p.endswith(".webp") else "image/jpeg")
        )
        data = aiohttp.FormData()
        data.add_field("chat_id", str(chat_id))
        data.add_field(
            "photo_file",
            photo_bytes,
            filename=os.path.basename(pstr),
            content_type=ctype,
        )
        data.add_field("rich_message", json.dumps({"blocks": blocks}))
        if markup:
            data.add_field("reply_markup", json.dumps(markup))
        if message_effect_id:
            data.add_field("message_effect_id", str(message_effect_id))
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as session:
            async with session.post(url, data=data) as resp:
                return await resp.json()

    payload: dict = {
        "chat_id": chat_id,
        "rich_message": {"blocks": blocks},
    }
    if markup:
        payload["reply_markup"] = markup
    if message_effect_id:
        payload["message_effect_id"] = str(message_effect_id)

    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as session:
        async with session.post(url, json=payload) as resp:
            return await resp.json()


async def edit_rich_message(
    chat_id: int | str,
    message_id: int,
    blocks: list[dict],
    reply_markup: types.InlineKeyboardMarkup | None = None,
) -> dict:
    if not config.BOT_TOKEN:
        return {"ok": False, "description": "BOT_TOKEN not configured"}
    url = f"https://api.telegram.org/bot{config.BOT_TOKEN}/editMessageText"
    payload: dict = {
        "chat_id": chat_id,
        "message_id": message_id,
        "rich_message": {"blocks": blocks},
    }
    markup = _convert_markup(reply_markup)
    if markup:
        payload["reply_markup"] = markup

    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as session:
        async with session.post(url, json=payload) as resp:
            return await resp.json()


def get_start_blocks(
    bot_user: str,
    support_channel: str | None = None,
    support_chat: str | None = None,
    has_photo: bool = False,
) -> list[dict]:
    chan_url = _tg_url(support_channel, "https://t.me/TooLateToBloom")
    chat_url = _tg_url(support_chat, getattr(config, "OWNER_LINK", "https://t.me/RohanDevta"))
    bot_link = f"https://t.me/{bot_user}" if bot_user else chan_url

    blocks: list[dict] = []
    if has_photo:
        blocks.append({
            "type": "photo",
            "photo": {
                "type": "photo",
                "media": "attach://photo_file",
            },
        })

    blocks.extend([
        {
            "type": "paragraph",
            "text": [
                {"type": "custom_emoji", "custom_emoji_id": "5902016123972358349", "alternative_text": "🛡"},
                "  ",
                {
                    "type": "url",
                    "url": bot_link,
                    "text": "˹ᴍᴀᴋɪ 𓆩⚔️𓆪 ɢᴜᴀʀᴅ♪",
                },
                "  ",
                {"type": "custom_emoji", "custom_emoji_id": "5316740183222140641", "alternative_text": "🕊️"},
                "\n\n",
                {"type": "custom_emoji", "custom_emoji_id": "5893321843149902412", "alternative_text": "✨"},
                "  ᴀᴅᴠᴀɴᴄᴇᴅ ɢʀᴏᴜᴘ ɢᴜᴀʀᴅɪᴀɴ & sᴇᴄᴜʀɪᴛʏ ʙᴏᴛ ғᴏʀ ᴛᴇʟᴇɢʀᴀᴍ ɢʀᴏᴜᴘs. ",
                {"type": "custom_emoji", "custom_emoji_id": "5893321843149902412", "alternative_text": "✨"},
            ],
        },
        {
            "type": "paragraph",
            "text": ["\u2800"],
        },
        {
            "type": "expandable_blockquote",
            "text": [
                {"type": "bold", "text": "ᴡʜʏ ᴄʜᴏᴏsᴇ ᴍᴀᴋɪ ɢᴜᴀʀᴅ ?\n\n"},
                {"type": "custom_emoji", "custom_emoji_id": "5893048571560726748", "alternative_text": "⚡️"},
                {"type": "bold", "text": "  sᴍᴀʀᴛ ᴍᴏᴅᴇʀᴀᴛɪᴏɴ — ʙᴀɴs, ᴍᴜᴛᴇs, ᴡᴀʀɴs & ᴘᴜʀɢᴇ\n\n"},
                {"type": "custom_emoji", "custom_emoji_id": "5902016123972358349", "alternative_text": "🛡"},
                {"type": "bold", "text": "  ᴀɴᴛɪ-sᴘᴀᴍ & ʟᴏᴄᴋs — ғʟᴏᴏᴅ, ᴄᴀᴘᴛᴄʜᴀ & ʀᴀɪᴅ sʜɪᴇʟᴅ\n\n"},
                {"type": "custom_emoji", "custom_emoji_id": "5893161718179173515", "alternative_text": "⚙️"},
                {"type": "bold", "text": "  ᴀᴜᴛᴏᴍᴀᴛɪᴏɴ — ᴡᴇʟᴄᴏᴍᴇs, ɴᴏᴛᴇs, ғɪʟᴛᴇʀs & ɴɪɢʜᴛ ᴍᴏᴅᴇ\n\n"},
                {"type": "custom_emoji", "custom_emoji_id": "5895770017458294953", "alternative_text": "💫"},
                {"type": "bold", "text": "  24×7 ɢʀᴏᴜᴘ ᴘʀᴏᴛᴇᴄᴛɪᴏɴ — ᴜʟᴛʀᴀ-ғᴀsᴛ & ᴢᴇʀᴏ ʟᴀɢ"},
            ],
        },
        {
            "type": "paragraph",
            "text": ["\u2800"],
        },
        {
            "type": "paragraph",
            "text": [
                {"type": "custom_emoji", "custom_emoji_id": "5212982655343141065", "alternative_text": "🛡"},
                " ᴠɪsɪᴛ  ғᴏʀ ᴍᴏʀᴇ...",
            ],
        },
        {
            "type": "buttons",
            "buttons": [
                {
                    "style": "primary",
                    "url": chat_url,
                    "text": [
                        {
                            "type": "custom_emoji",
                            "custom_emoji_id": "5199612362021157840",
                            "alternative_text": "❄️",
                        },
                        "  Support Chat",
                    ],
                },
                {
                    "style": "primary",
                    "url": chan_url,
                    "text": [
                        {
                            "type": "custom_emoji",
                            "custom_emoji_id": "5398024200235529935",
                            "alternative_text": "❄️",
                        },
                        "  Support Channel",
                    ],
                },
            ],
        },
        {
            "type": "paragraph",
            "text": ["\u2800"],
        },
        {
            "type": "paragraph",
            "text": [
                {"type": "custom_emoji", "custom_emoji_id": "5893402730268987918", "alternative_text": "🍀"},
                "  ",
                {"type": "bold", "text": "ᴜɴʟᴇᴀsʜ ᴍᴀᴋɪ ɢᴜᴀʀᴅ ɪɴ ʏᴏᴜʀ ɢʀᴏᴜᴘ — ᴛᴀᴘ ʙᴇʟᴏᴡ ᴛᴏ ᴀᴅᴅ ᴍᴇ !"},
            ],
        },
    ])
    return blocks


def _cmd_item(emoji_id: str, fallback: str, desc: str) -> dict:
    return {
        "text": [
            {"type": "custom_emoji", "custom_emoji_id": emoji_id, "alternative_text": fallback},
            f" {desc}",
        ],
        "align": "left",
    }


def _cat_header(emoji_id: str, fallback: str, title: str) -> dict:
    return {
        "text": [
            {"type": "custom_emoji", "custom_emoji_id": emoji_id, "alternative_text": fallback},
            {"type": "bold", "text": f" {title}"},
        ],
        "is_header": True,
        "colspan": 2,
        "align": "left",
    }


def get_help_menu_blocks(
    total_cmds: int,
    total_sections: int,
    owner: bool = False,
) -> list[dict]:
    cells = [
        [_cat_header("5902016123972358349", "🛡", "MODERATION & PURGE")],
        [
            {"text": [{"type": "code", "text": "/ban /unban /kick"}], "align": "left"},
            _cmd_item("5453991094435997597", "⚔️", "Remove or unban members"),
        ],
        [
            {"text": [{"type": "code", "text": "/mute /tmute"}], "align": "left"},
            _cmd_item("6257757136839774012", "🔇", "Silence or timed mute"),
        ],
        [
            {"text": [{"type": "code", "text": "/warn /warns"}], "align": "left"},
            _cmd_item("5904692292324692386", "⚠️", "Track & limit warnings"),
        ],
        [
            {"text": [{"type": "code", "text": "/purge /del"}], "align": "left"},
            _cmd_item("5904542823167824187", "🗑", "Bulk delete group history"),
        ],
        [
            {"text": [{"type": "code", "text": "/promote /demote"}], "align": "left"},
            _cmd_item("5893376775781617954", "👑", "Manage admin privileges"),
        ],
        [_cat_header("6258239736545021832", "🔒", "SECURITY & ANTI-SPAM")],
        [
            {"text": [{"type": "code", "text": "/lock /unlock"}], "align": "left"},
            _cmd_item("6258239736545021832", "🔒", "Lock media, links & forwards"),
        ],
        [
            {"text": [{"type": "code", "text": "/setflood /shield"}], "align": "left"},
            _cmd_item("5893048571560726748", "⚡", "Anti-flood & raid defence"),
        ],
        [
            {"text": [{"type": "code", "text": "/captcha /welcome"}], "align": "left"},
            _cmd_item("5355051922862653659", "🤖", "Verify & greet new joins"),
        ],
        [
            {"text": [{"type": "code", "text": "/linkdel /editguard"}], "align": "left"},
            _cmd_item("5902449142575141204", "🔗", "Clean spam links & edits"),
        ],
        [
            {"text": [{"type": "code", "text": "/nightmode"}], "align": "left"},
            _cmd_item("5316575093269214796", "⏱", "Auto-close group at night"),
        ],
        [_cat_header("5893321843149902412", "✨", "NOTES, TOOLS & STATS")],
        [
            {"text": [{"type": "code", "text": "/save /filter /rules"}], "align": "left"},
            _cmd_item("5895440460322706085", "📌", "Notes, auto-replies & rules"),
        ],
        [
            {"text": [{"type": "code", "text": "/q /fq /tq"}], "align": "left"},
            _cmd_item("6255560325492379134", "🗒", "Render quote stickers"),
        ],
        [
            {"text": [{"type": "code", "text": "/chatfight /top"}], "align": "left"},
            _cmd_item("5895444149699612825", "📊", "Activity leaderboards"),
        ],
        [
            {"text": [{"type": "code", "text": "/ping /id"}], "align": "left"},
            _cmd_item("5319164151094849427", "📶", "Latency & peer ID lookup"),
        ],
    ]

    if owner:
        cells.extend([
            [_cat_header("5893376775781617954", "👑", "OWNER PANEL")],
            [
                {"text": [{"type": "code", "text": "/owner /groups"}], "align": "left"},
                _cmd_item("5893161718179173515", "⚙️", "Managed groups & rights"),
            ],
            [
                {"text": [{"type": "code", "text": "/gban /massban"}], "align": "left"},
                _cmd_item("5893185207355315979", "🔥", "Cross-group enforcement"),
            ],
            [
                {"text": [{"type": "code", "text": "/broadcast /gsay"}], "align": "left"},
                _cmd_item("5431374840332302296", "🔔", "Global broadcast & post"),
            ],
        ])

    return [
        {
            "type": "paragraph",
            "text": [
                {"type": "custom_emoji", "custom_emoji_id": "5893494861612455015", "alternative_text": "⭐"},
                "  ",
                {"type": "bold", "text": "HELP & COMMANDS"},
            ],
        },
        {
            "type": "paragraph",
            "text": ["\u2800"],
        },
        {
            "type": "expandable_blockquote",
            "text": [
                {"type": "custom_emoji", "custom_emoji_id": "5893321843149902412", "alternative_text": "✨"},
                "  ",
                {
                    "type": "bold",
                    "text": f"EXPLORE ALL {total_cmds} COMMANDS ACROSS {total_sections} MODULES BELOW.\n\n",
                },
                {"type": "custom_emoji", "custom_emoji_id": "5895440460322706085", "alternative_text": "📌"},
                "  ᴛᴀᴘ ᴀɴʏ ᴍᴏᴅᴜʟᴇ ʙᴜᴛᴛᴏɴ ʙᴇʟᴏᴡ ғᴏʀ ғᴜʟʟ ᴜsᴀɢᴇ, ᴏʀ sᴇɴᴅ ",
                {"type": "code", "text": "/help ban"},
                " ᴛᴏ ᴊᴜᴍᴘ ᴅɪʀᴇᴄᴛʟʏ.",
            ],
        },
        {
            "type": "paragraph",
            "text": ["\u2800"],
        },
        {
            "type": "table",
            "is_bordered": True,
            "is_striped": True,
            "cells": cells,
        },
    ]


_TAG_TOKEN_RE = re.compile(r"(<(?:b|code|i)>.*?</(?:b|code|i)>)", re.IGNORECASE | re.DOTALL)


def _html_to_rich_segments(raw_html: str) -> list[dict | str]:
    """Convert simple <b> / <code> / <i> HTML fragments into Bot API rich-message segments."""
    text = " ".join(str(raw_html or "").split())
    if not text:
        return []
    parts: list[dict | str] = []
    for chunk in _TAG_TOKEN_RE.split(text):
        if not chunk:
            continue
        low = chunk.lower()
        if low.startswith("<b>") and low.endswith("</b>"):
            inner = html.unescape(re.sub(r"<[^>]+>", "", chunk[3:-4]))
            if inner:
                parts.append({"type": "bold", "text": inner})
        elif low.startswith("<code>") and low.endswith("</code>"):
            inner = html.unescape(re.sub(r"<[^>]+>", "", chunk[6:-7]))
            if inner:
                parts.append({"type": "code", "text": inner})
        elif low.startswith("<i>") and low.endswith("</i>"):
            inner = html.unescape(re.sub(r"<[^>]+>", "", chunk[3:-4]))
            if inner:
                parts.append({"type": "italic", "text": inner})
        else:
            plain = html.unescape(re.sub(r"<[^>]+>", "", chunk))
            if plain:
                parts.append(plain)
    return parts or [""]


def get_category_blocks(
    title: str,
    desc: str,
    module_rows: list[tuple[str, str, int]],
    total_cmds: int,
    icon_id: str = "5893494861612455015",
) -> list[dict]:
    """Render a category overview using a bordered 2-column row/column table."""
    cells: list[list[dict]] = [
        [
            {
                "text": [
                    {"type": "custom_emoji", "custom_emoji_id": icon_id, "alternative_text": "🛡"},
                    {"type": "bold", "text": " MODULE"},
                ],
                "is_header": True,
                "align": "left",
            },
            {
                "text": [
                    {"type": "custom_emoji", "custom_emoji_id": "5895444149699612825", "alternative_text": "📊"},
                    {"type": "bold", "text": " COMMANDS"},
                ],
                "is_header": True,
                "align": "left",
            },
        ]
    ]
    for mod_icon, mod_name, count in module_rows:
        cells.append([
            {
                "text": [
                    {"type": "custom_emoji", "custom_emoji_id": mod_icon, "alternative_text": "⚙️"},
                    {"type": "bold", "text": f" {mod_name}"},
                ],
                "align": "left",
            },
            {"text": [{"type": "code", "text": f"{count} cmds"}], "align": "left"},
        ])

    return [
        {
            "type": "paragraph",
            "text": [
                {"type": "custom_emoji", "custom_emoji_id": icon_id, "alternative_text": "🛡"},
                "  ",
                {"type": "bold", "text": f"{title.upper()}  ({total_cmds} ᴄᴍᴅs)"},
            ],
        },
        {"type": "paragraph", "text": ["\u2800"]},
        {
            "type": "blockquote",
            "text": [
                {"type": "custom_emoji", "custom_emoji_id": "5893321843149902412", "alternative_text": "✨"},
                "  ",
                *_html_to_rich_segments(desc),
            ],
        },
        {"type": "paragraph", "text": ["\u2800"]},
        {
            "type": "table",
            "is_bordered": True,
            "is_striped": True,
            "cells": cells,
        },
    ]


def get_section_blocks(
    title: str,
    intro: str,
    commands: list[tuple[str, str]],
    note: str | None = None,
    page: int = 1,
    total_pages: int = 1,
    icon_id: str = "5902016123972358349",
) -> list[dict]:
    """Render any /help module page as a Mikasa-style bordered 2-column row/column table."""
    heading = f"{title} · {page}/{total_pages}" if total_pages > 1 else title
    cells: list[list[dict]] = [
        [
            {
                "text": [
                    {"type": "custom_emoji", "custom_emoji_id": icon_id, "alternative_text": "🛡"},
                    {"type": "bold", "text": " COMMAND"},
                ],
                "is_header": True,
                "align": "left",
            },
            {
                "text": [
                    {"type": "custom_emoji", "custom_emoji_id": "5893321843149902412", "alternative_text": "✨"},
                    {"type": "bold", "text": " DESCRIPTION"},
                ],
                "is_header": True,
                "align": "left",
            },
        ]
    ]
    for usage, desc in commands:
        cells.append([
            {"text": [{"type": "code", "text": str(usage)}], "align": "left"},
            {
                "text": [
                    {"type": "custom_emoji", "custom_emoji_id": icon_id, "alternative_text": "🛡"},
                    " ",
                    *_html_to_rich_segments(desc),
                ],
                "align": "left",
            },
        ])

    blocks: list[dict] = [
        {
            "type": "paragraph",
            "text": [
                {"type": "custom_emoji", "custom_emoji_id": icon_id, "alternative_text": "🛡"},
                "  ",
                {"type": "bold", "text": heading},
            ],
        },
    ]
    if page == 1 and intro:
        blocks.extend([
            {"type": "paragraph", "text": ["\u2800"]},
            {
                "type": "expandable_blockquote",
                "text": [
                    {"type": "custom_emoji", "custom_emoji_id": "5893321843149902412", "alternative_text": "✨"},
                    "  ",
                    *_html_to_rich_segments(intro),
                ],
            },
        ])

    blocks.extend([
        {"type": "paragraph", "text": ["\u2800"]},
        {
            "type": "table",
            "is_bordered": True,
            "is_striped": True,
            "cells": cells,
        },
    ])

    footer_segs: list[dict | str] = []
    if total_pages > 1:
        footer_segs.extend([
            {"type": "custom_emoji", "custom_emoji_id": "5316575093269214796", "alternative_text": "⏱"},
            {"type": "italic", "text": f"  ᴘᴀɢᴇ {page} ᴏғ {total_pages} — ᴜsᴇ ɴᴇxᴛ / ᴘʀᴇᴠ ғᴏʀ ᴍᴏʀᴇ."},
        ])
    if note:
        if footer_segs:
            footer_segs.append("\n")
        footer_segs.extend([
            {"type": "custom_emoji", "custom_emoji_id": "5895440460322706085", "alternative_text": "📌"},
            {"type": "bold", "text": "  ɴᴏᴛᴇ : "},
            *_html_to_rich_segments(note),
        ])
    if footer_segs:
        blocks.extend([
            {"type": "paragraph", "text": ["\u2800"]},
            {"type": "paragraph", "text": footer_segs},
        ])

    return blocks
