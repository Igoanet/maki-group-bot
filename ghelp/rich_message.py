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
import logging
import os
import re
import aiohttp
from pyrogram import types

from ghelp.config import config

logger = logging.getLogger(__name__)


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
                res = await resp.json()
                if not res.get('ok'):
                    logger.warning('sendRichMessage(photo) failed: %s', res.get('description'))
                return res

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
            res = await resp.json()
            if not res.get('ok'):
                logger.warning('rich_message API call failed (%s): %s', url.rsplit('/', 1)[-1], res.get('description'))
            return res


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
            res = await resp.json()
            if not res.get('ok'):
                logger.warning('rich_message API call failed (%s): %s', url.rsplit('/', 1)[-1], res.get('description'))
            return res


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



_PAGE_SUMMARIES = {
    1: "ᴍᴏᴅᴇʀᴀᴛɪᴏɴ, ᴡᴀʀɴs & ᴀɴᴛɪ-sᴘᴀᴍ ᴅᴇғᴇɴᴄᴇ",
    2: "ᴍᴇᴍʙᴇʀs, ɴᴏᴛᴇs, ғɪʟᴛᴇʀs & ᴄʟᴇᴀɴᴜᴘ",
    3: "ᴜᴛɪʟɪᴛɪᴇs, sᴇᴛᴛɪɴɢs & ғᴇᴅᴇʀᴀᴛɪᴏɴs",
}


def get_help_menu_blocks(
    total_cmds: int,
    total_sections: int,
    owner: bool = False,
    page: int = 1,
    total_pages: int = 1,
) -> list[dict]:
    page_tag = f"  ·  ᴘᴀɢᴇ {page}/{total_pages}" if total_pages > 1 else ""
    focus = _PAGE_SUMMARIES.get(page, "ᴄᴏᴍᴘʟᴇᴛᴇ ɢʀᴏᴜᴘ ᴍᴀɴᴀɢᴇᴍᴇɴᴛ sᴜɪᴛᴇ")
    return [
        {
            "type": "paragraph",
            "text": [
                {"type": "custom_emoji", "custom_emoji_id": "5902016123972358349", "alternative_text": "🛡"},
                "  ",
                {"type": "bold", "text": "˹ᴍᴀᴋɪ 𓆩⚔️𓆪 ɢᴜᴀʀᴅ♪ · ᴄᴏᴍᴍᴀɴᴅ ᴠᴀᴜʟᴛ"},
                "\n",
                {"type": "custom_emoji", "custom_emoji_id": "5895444149699612825", "alternative_text": "📊"},
                f"  {total_cmds} ᴄᴏᴍᴍᴀɴᴅs  ·  {total_sections} ᴍᴏᴅᴜʟᴇs{page_tag}",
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
                {"type": "bold", "text": f"  {focus}\n\n"},
                {"type": "custom_emoji", "custom_emoji_id": "5893048571560726748", "alternative_text": "⚡"},
                "  ʙᴜɪʟᴛ ғᴏʀ ᴢᴇʀᴏ-ʟᴀɢ ɢʀᴏᴜᴘ ᴅᴇғᴇɴᴄᴇ, sɪʟᴇɴᴛ ᴀɴᴛɪ-ʀᴀɪᴅ & ʀɪɢʜᴛs ᴇɴғᴏʀᴄᴇᴍᴇɴᴛ.\n",
                {"type": "custom_emoji", "custom_emoji_id": "5895440460322706085", "alternative_text": "📌"},
                "  ʀᴇᴘʟʏ ᴛᴏ ᴀ ᴍᴇssᴀɢᴇ ᴏʀ ᴘᴀss ",
                {"type": "code", "text": "@user"},
                " / ",
                {"type": "code", "text": "id"},
                " ᴛᴏ ᴛᴀʀɢᴇᴛ ᴍᴇᴍʙᴇʀs.\n",
                {"type": "custom_emoji", "custom_emoji_id": "5397674675796985688", "alternative_text": "🔍"},
                "  ᴘʀᴇғɪxᴇs ",
                {"type": "code", "text": "/ ! ?"},
                "  ·  ᴅɪʀᴇᴄᴛ ʟᴏᴏᴋᴜᴘ : ",
                {"type": "code", "text": "/help ban"},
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
                {"type": "bold", "text": "ᴄʜᴏᴏsᴇ ᴀ ᴍᴏᴅᴜʟᴇ ʙᴇʟᴏᴡ ᴛᴏ ᴠɪᴇᴡ ɪᴛs ᴄᴏᴍᴍᴀɴᴅ ᴛᴀʙʟᴇ"},
            ],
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
                parts.append(inner)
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
            "type": "expandable_blockquote",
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
            {"type": "bold", "text": f"  ᴘᴀɢᴇ {page} ᴏғ {total_pages} — ᴜsᴇ ɴᴇxᴛ / ᴘʀᴇᴠ ғᴏʀ ᴍᴏʀᴇ."},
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
