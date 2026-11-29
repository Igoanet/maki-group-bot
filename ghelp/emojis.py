"""Centralized Telegram Premium Animated Custom Emojis for Maki Guard.

Ported from Mikasa Music Bot's curated animated custom-emoji registry:
- ProtectStatus / AdaptiveStatus / OutlineEmoji / vector_icons_by_fStikBot
- AnimatedActions / Rnxtcx_by_fStikBot / MorkovkaAdaptive / Easy_Theme
"""

from typing import Union


def tg_emoji(emoji_id: Union[str, int], fallback: str) -> str:
    """Format a Telegram <tg-emoji> tag with fallback for plain clients."""
    return f'<tg-emoji emoji-id="{emoji_id}">{fallback}</tg-emoji>'


EMOJI_IDS = {
    # Security, Moderation & Guard
    "shield": "5902016123972358349",           # 🛡 ProtectStatus
    "shield_alt": "5212982655343141065",       # 🛡 AnimatedActions
    "lock": "6258239736545021832",             # 🔒 Rnxtcx
    "key": "6257963359694491109",              # 🔑 Rnxtcx
    "sword": "5453991094435997597",            # ⚔️ vector_icons
    "dove": "5316740183222140641",             # 🕊️ AdaptiveStatus
    "crown": "5893376775781617954",            # 👑 ProtectStatus
    "diamond": "5264892613630111886",          # 💎 vector_icons
    "pin": "5895440460322706085",              # 📌 ProtectStatus
    "trash": "5904542823167824187",            # 🗑 ProtectStatus
    "mute_mic": "6257757136839774012",         # 🔇 Rnxtcx
    "mic": "6246851227032753502",              # 🎙 Statausproxtara

    # Identity & Members
    "user": "5902335789798265487",             # 👤 ProtectStatus
    "users": "5316705578670636235",            # 👥 AdaptiveStatus
    "tag": "5902449142575141204",              # 🔗 ProtectStatus
    "id": "5902449142575141204",               # 🆔 ProtectStatus
    "bot": "5355051922862653659",              # 🤖 OutlineEmoji
    "angel": "5341350410252723241",            # 😇 OutlineEmoji

    # Time & Alerts
    "clock": "5316575093269214796",            # ⏱️ ProtectStatus
    "duration": "5258113901106580375",         # ⏳ vector_icons
    "bell": "5431374840332302296",             # 🔔 vector_icons
    "alert": "5904692292324692386",            # ⚠️ ProtectStatus
    "warning": "5893072412924187198",          # ❗️ ProtectStatus

    # Aesthetic & Highlights
    "sparkles": "5893321843149902412",         # ✨ ProtectStatus
    "star": "5893494861612455015",             # ⭐ ProtectStatus
    "lightning": "5893048571560726748",        # ⚡ ProtectStatus
    "dizzy": "5895770017458294953",            # 💫 ProtectStatus
    "fire": "5893185207355315979",             # 🔥 ProtectStatus
    "start_flame": "5190600446892326598",      # 🔥 Easy_Theme
    "heart": "5442678635909621223",            # ❤️ OutlineEmoji
    "leaf": "5893402730268987918",             # 🍀 ProtectStatus
    "halloween_leaf": "5253944419870062295",   # 🍃 HalloweenTeamEmoji
    "snow_chat": "5199612362021157840",        # ❄️ MorkovkaAdaptive
    "snow_chan": "5398024200235529935",        # ❄️ MorkovkaAdaptive

    # Status, Navigation & Utility
    "check": "5895514131896733546",            # ✅ ProtectStatus
    "cross": "5893163582194978381",            # ❌ ProtectStatus
    "gear": "5893161718179173515",             # ⚙️ ProtectStatus
    "stats": "5895444149699612825",            # 📊 ProtectStatus
    "ping": "5319164151094849427",             # 📶 AdaptiveStatus
    "rocket": "5372917041193828849",           # 🚀 OutlineEmoji
    "search": "5397674675796985688",           # 🔍 MorkovkaAdaptive
    "add": "5213002459437342368",              # 💾 AnimatedActions
    "notes": "5892966078123872045",            # 🎶 ProtectStatus
    "headphone": "6269555901628159084",        # 🎧 TgEmodziBot
    "replay": "6257944822615641633",           # 🔄 Rnxtcx
    "back": "6257833351034441574",             # ↩️ Rnxtcx
    "forward": "6258229583242333883",          # ↪️ Rnxtcx
    "door": "6255624844491100107",             # 🚪 Rnxtcx
    "more": "6257933226203942567",             # ↗️ Rnxtcx
    "protect_back": "5881992582711480058",     # ⬅️ Protecting
}

# Pre-formatted HTML tags
SHIELD = tg_emoji(EMOJI_IDS["shield"], "🛡️")
LOCK = tg_emoji(EMOJI_IDS["lock"], "🔒")
KEY = tg_emoji(EMOJI_IDS["key"], "🔑")
SWORD = "⚔️"  # Clean unicode inside signature brand title
DOVE = tg_emoji(EMOJI_IDS["dove"], "🕊️")
CROWN = tg_emoji(EMOJI_IDS["crown"], "👑")
DIAMOND = tg_emoji(EMOJI_IDS["diamond"], "💎")
PIN = tg_emoji(EMOJI_IDS["pin"], "📌")
TRASH = tg_emoji(EMOJI_IDS["trash"], "🗑️")
MIC = tg_emoji(EMOJI_IDS["mic"], "🎙️")
MUTE_MIC = tg_emoji(EMOJI_IDS["mute_mic"], "🔇")

USER = tg_emoji(EMOJI_IDS["user"], "👤")
USERS = tg_emoji(EMOJI_IDS["users"], "👥")
TAG = tg_emoji(EMOJI_IDS["tag"], "🔗")
ID = tg_emoji(EMOJI_IDS["id"], "🆔")
BOT = tg_emoji(EMOJI_IDS["bot"], "🤖")

CLOCK = tg_emoji(EMOJI_IDS["clock"], "⏱️")
DURATION = tg_emoji(EMOJI_IDS["duration"], "⏳")
BELL = tg_emoji(EMOJI_IDS["bell"], "🔔")
ALERT = tg_emoji(EMOJI_IDS["alert"], "⚠️")
WARNING = tg_emoji(EMOJI_IDS["warning"], "❗️")

SPARKLES = tg_emoji(EMOJI_IDS["sparkles"], "✨")
STAR = tg_emoji(EMOJI_IDS["star"], "⭐")
LIGHTNING = tg_emoji(EMOJI_IDS["lightning"], "⚡")
DIZZY = tg_emoji(EMOJI_IDS["dizzy"], "💫")
FIRE = tg_emoji(EMOJI_IDS["fire"], "🔥")
HEART = tg_emoji(EMOJI_IDS["heart"], "❤️")
LEAF = tg_emoji(EMOJI_IDS["leaf"], "🍀")

CHECK = tg_emoji(EMOJI_IDS["check"], "✅")
CROSS = tg_emoji(EMOJI_IDS["cross"], "❌")
GEAR = tg_emoji(EMOJI_IDS["gear"], "⚙️")
STATS = tg_emoji(EMOJI_IDS["stats"], "📊")
PING = tg_emoji(EMOJI_IDS["ping"], "📶")
ROCKET = tg_emoji(EMOJI_IDS["rocket"], "🚀")
SEARCH = tg_emoji(EMOJI_IDS["search"], "🔍")
ADD = tg_emoji(EMOJI_IDS["add"], "💾")
NOTES = tg_emoji(EMOJI_IDS["notes"], "📝")
HEADPHONE = tg_emoji(EMOJI_IDS["headphone"], "🎧")
REPLAY = tg_emoji(EMOJI_IDS["replay"], "🔄")

# Help-section -> animated button icon_custom_emoji_id mapping
SECTION_ICON_IDS: dict[str, str] = {
    "admin": EMOJI_IDS["shield"],
    "warns": EMOJI_IDS["alert"],
    "purges": EMOJI_IDS["trash"],
    "pins": EMOJI_IDS["pin"],
    "promote": EMOJI_IDS["crown"],
    "reports": EMOJI_IDS["bell"],
    "approval": EMOJI_IDS["check"],
    "flood": EMOJI_IDS["lightning"],
    "locks": EMOJI_IDS["lock"],
    "lock_types": EMOJI_IDS["key"],
    "blocklist": EMOJI_IDS["cross"],
    "shield": EMOJI_IDS["shield_alt"],
    "linkdel": EMOJI_IDS["tag"],
    "editguard": EMOJI_IDS["warning"],
    "egexempt": EMOJI_IDS["angel"],
    "captcha": EMOJI_IDS["bot"],
    "welcome": EMOJI_IDS["sparkles"],
    "join_requests": EMOJI_IDS["door"],
    "tagall": EMOJI_IDS["users"],
    "vc_monitor": EMOJI_IDS["headphone"],
    "notes": EMOJI_IDS["pin"],
    "filters": EMOJI_IDS["search"],
    "formatting": EMOJI_IDS["star"],
    "buttons": EMOJI_IDS["diamond"],
    "quotes": EMOJI_IDS["notes"],
    "autodel": EMOJI_IDS["duration"],
    "clean_commands": EMOJI_IDS["trash"],
    "clean_service": EMOJI_IDS["leaf"],
    "nightmode": EMOJI_IDS["clock"],
    "tools": EMOJI_IDS["gear"],
    "chatfight": EMOJI_IDS["stats"],
    "reminders": EMOJI_IDS["bell"],
    "afk": EMOJI_IDS["clock"],
    "extras": EMOJI_IDS["sparkles"],
    "misc": EMOJI_IDS["star"],
    "commands": EMOJI_IDS["search"],
    "settings": EMOJI_IDS["gear"],
    "connections": EMOJI_IDS["tag"],
    "disabling": EMOJI_IDS["mute_mic"],
    "import_export": EMOJI_IDS["add"],
    "fed": EMOJI_IDS["shield"],
    "owner": EMOJI_IDS["crown"],
    "massowner": EMOJI_IDS["fire"],
    "modernfeatures": EMOJI_IDS["diamond"],
    "more": EMOJI_IDS["more"],
}
