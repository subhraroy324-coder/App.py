#!/usr/bin/env python3
"""
VERNEX // SHAYAN_EXPLORER — Full API Shop Telegram Bot
Admin Panel + API Shop + Wallet + Reseller + Razorpay QR + Key Management + URL Tracking
"""

import asyncio
import base64
from datetime import date, datetime, timedelta, timezone
import io
import json
import logging
import os
from pathlib import Path
import secrets
import sys
import time

import aiohttp
from telegram import (
    BotCommand, InlineKeyboardButton, InlineKeyboardMarkup,
    KeyboardButton, MenuButtonCommands, ReplyKeyboardMarkup, Update,
)
from telegram.constants import ChatType
from telegram.error import TelegramError
from telegram.ext import (
    ApplicationBuilder, CallbackQueryHandler, CommandHandler,
    ContextTypes, MessageHandler, filters,
)

# ---------- Logging ----------
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO, stream=sys.stdout,
)
logger = logging.getLogger("VERNEX_BOT")

# ---------- CONFIG ----------
BOT_TOKEN        = "9215197104:AAF4q7uh_duaFuKquq8lKMkk6WvgR1KCBKk".strip()
API_KEY          = "shayan".strip()
BASE_URL         = "https://asgardx5.up.railway.app/api".strip()
OWNER_HANDLE     = "@asgardx5"
BRAND_TAG        = "VERNEX // SHAYAN_EXPLORER"
ADMIN_ID         = 9248817574
UNLIMITED_IDS    = {9248817574}
DAILY_CREDIT_LIMIT = 5

RAZORPAY_KEY_ID     = "rzp_live_U4qnvTurDks4j4".strip()
RAZORPAY_KEY_SECRET = "PJCZLlwKHTpKooF4bQ7lCfUW".strip()
RAZORPAY_API_BASE   = "https://api.razorpay.com/v1"

BASE_DIR       = Path(__file__).resolve().parent
DATA_FILE_PATH = BASE_DIR / "bot_data.json"

AUTO_DELETE_SECONDS     = 60
AUTO_DELETE_LONG_SECONDS = 180

# ---------- ALL APIs ----------
TOOLS = {
    "num2pic":     ("🖼️ Number to Photo",                "num2pic",     "number",   {}, []),
    "number":      ("📱 Phone Number Lookup",            "number",      "num",      {}, []),
    "address":     ("📍 Address Lookup",                 "address",     "address",  {}, []),
    "email":       ("📧 Email Lookup",                   "email",       "email",    {}, []),
    "numleak":     ("🚨 Number Exposure Check",          "numleak",     "num",      {}, []),
    "pk":          ("📞 Phone Lookup (PK)",              "pk",          "num",      {}, []),
    "name":        ("🪪 Name Lookup",                    "name",        "name",     {}, []),
    "adv":         ("⚡ Advanced Lookup",                "adv",         "num",      {}, []),
    "paytm":       ("💳 Paytm Account Info",             "paytm",       "num",      {}, []),
    "calltracer":  ("📡 Call Trace Lookup",              "calltracer",  "num",      {}, []),
    "imei":        ("📟 IMEI Lookup",                    "imei",        "imei",     {}, []),
    "bomber":      ("💥 SMS Dispatch Test",              "bomber",      "number",   {"counter": "5"}, ["counter"]),
    "pincode":     ("📮 Postal Code Lookup",             "pincode",     "pin",      {}, []),
    "ip":          ("🌐 IP Address Lookup",              "ip",          "ip",       {}, []),
    "aadhar":      ("🪪 Aadhaar Lookup",                 "aadhar",      "num",      {}, []),
    "adharfamily": ("👨‍👩‍👧‍👦 Aadhaar Household Lookup",     "adharfamily", "num",      {}, []),
    "voter":       ("🗳️ Voter ID Lookup",                "voter",       "id",       {}, []),
    "upi":         ("💸 UPI ID Lookup",                  "upi",         "upi",      {}, []),
    "numtoupi":    ("🔢 Number to UPI Lookup",           "numtoupi",    "num",      {}, []),
    "name2gstin":  ("🏢 Entity Name to GSTIN",           "name2gstin",  "name",     {}, []),
    "pantogstin":  ("🧾 PAN to GSTIN Lookup",            "pantogstin",  "pan",      {}, []),
    "pan":         ("💳 PAN Lookup",                     "pan",         "pan",      {}, []),
    "panadv":      ("📊 PAN Detailed Lookup",            "panadv",      "pan",      {}, []),
    "gstin2pan":   ("🔄 GSTIN to PAN Lookup",            "gstin2pan",   "gstin",    {}, []),
    "gstreturns":  ("📑 GST Filing Records",             "gstreturns",  "gstin",    {}, ["financial_year"]),
    "ifsc":        ("🏦 IFSC Code Lookup",               "ifsc",        "ifsc",     {}, []),
    "vehicle":     ("🚗 Vehicle Registration Lookup",    "vehicle",     "vehicle",  {}, []),
    "veh2":        ("🚘 Vehicle Lookup v2",              "veh2",        "vehicle",  {}, []),
    "veh2num":     ("🔍 Vehicle to Number Lookup",       "veh2num",     "vehicle",  {}, []),
    "num2veh":     ("🔢 Number to Vehicle Lookup",       "num2veh",     "num",      {}, []),
    "fastag":      ("🛣️ FASTag Lookup",                  "fastag",      "vehicle",  {}, []),
    "challan":     ("🚨 Traffic Challan Lookup",         "challan",     "vehicle",  {}, []),
    "rcpdf":       ("📄 Registration Certificate Lookup","rcpdf",       "vehicle",  {}, []),
    "rcchip":      ("💾 RC Chip Lookup",                 "rcchip",      "vehicle",  {}, []),
    "insta":       ("📸 Instagram Profile Lookup",       "insta",       "username", {}, []),
    "tg":          ("✈️ Telegram Profile Lookup",        "tg",          "info",     {}, []),
    "tgidinfo":    ("🆔 Telegram ID Lookup",             "tgidinfo",    "id",       {}, []),
    "snap":        ("👻 Snapchat Profile Lookup",        "snap",        "username", {}, []),
    "git":         ("💻 GitHub Profile Lookup",          "git",         "username", {}, []),
    "ff":          ("🎮 Free Fire UID Lookup",           "ff",          "uid",      {}, []),
    "bgmi":        ("🎯 BGMI UID Lookup",                "bgmi",        "uid",      {}, []),
    "music":       ("🎵 Audio Track Retrieval",          "music",       "song",     {}, []),
}

API_PLANS = {
    "1w":       {"label": "📅 1 Week",    "days": 7,   "price": 29},
    "1m":       {"label": "📅 1 Month",   "days": 30,  "price": 79},
    "3m":       {"label": "📅 3 Months",  "days": 90,  "price": 199},
    "lifetime": {"label": "♾️ Lifetime",  "days": None,"price": 499},
}

RESELLER_PRICE = 119
RESELLER_DISCOUNT = 0.20

# ---------- Helpers ----------
def _safe_md(text: str) -> str:
    return str(text).replace("`", "'").replace("*", "").replace("_", "-")

def _atomic_write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(f"{path.suffix}.tmp.{os.getpid()}")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)

def _default_event_config(prompt: str) -> dict:
    return {"media_mode": "dp", "file_id": None, "prompt": prompt}

DEFAULT_WELCOME_PROMPT = (
    "🎉✨ Welcome to {chat_title}! 🚀💎\n"
    "👤 Name: {name}\n🏷️ Username: {username}\n🆔 Chat ID: {chat_id}"
)
DEFAULT_LEAVE_PROMPT = (
    "👋💨 Member left {chat_title}! 📉💔\n"
    "👤 Name: {name}\n🏷️ Username: {username}\n🆔 Chat ID: {chat_id}"
)

def load_persistent_data() -> dict:
    default = {
        "credits": {}, "processed_payments": [], "force_channels": [],
        "known_chats": [], "cloned_bots": {}, "verified_contacts": {},
        "api_keys": {}, "orders": [], "reseller_users": [],
        "buy_video_file_id": None, "log_group_id": None,
        "clone_bio": "💎 THE BOT IS CLONED BY @asgardx5_bot ⚡\n🔎 OSINT",
        "clone_description": "💎 THE BOT IS CLONED BY @asgardx5_bot ⚡\n🔎 OSINT",
        "welcome_config": _default_event_config(DEFAULT_WELCOME_PROMPT),
        "leave_config": _default_event_config(DEFAULT_LEAVE_PROMPT),
    }
    if not DATA_FILE_PATH.exists():
        return default
    try:
        with open(DATA_FILE_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            for k, v in default.items():
                data.setdefault(k, v)
            return data
    except Exception as exc:
        logger.warning("Failed to load: %s", exc)
        return default

def save_persistent_data(context: ContextTypes.DEFAULT_TYPE) -> None:
    payload = {
        "credits": {str(uid): rec for uid, rec in context.bot_data.get("credits_store", {}).items()},
        "processed_payments": list(context.bot_data.get("processed_payments", set())),
        "force_channels": list(context.bot_data.get("force_channels", [])),
        "known_chats": list(context.bot_data.get("known_chats", set())),
        "cloned_bots": context.bot_data.get("cloned_bots", {}),
        "verified_contacts": context.bot_data.get("verified_contacts", {}),
        "api_keys": context.bot_data.get("api_keys", {}),
        "orders": context.bot_data.get("orders", []),
        "reseller_users": list(context.bot_data.get("reseller_users", [])),
        "buy_video_file_id": context.bot_data.get("buy_video_file_id"),
        "log_group_id": context.bot_data.get("log_group_id"),
        "clone_bio": str(context.bot_data.get("clone_bio", "")),
        "clone_description": str(context.bot_data.get("clone_description", "")),
        "welcome_config": context.bot_data.get("welcome_config", _default_event_config(DEFAULT_WELCOME_PROMPT)),
        "leave_config": context.bot_data.get("leave_config", _default_event_config(DEFAULT_LEAVE_PROMPT)),
    }
    try:
        _atomic_write_json(DATA_FILE_PATH, payload)
    except Exception as exc:
        logger.warning("Failed to save: %s", exc)

# ---------- Auto-delete ----------
def schedule_auto_delete(bot, chat_id: int, message_id: int, delay: int = AUTO_DELETE_SECONDS) -> None:
    async def _delete():
        try:
            await asyncio.sleep(delay)
            await bot.delete_message(chat_id=chat_id, message_id=message_id)
        except Exception:
            pass
    asyncio.create_task(_delete())

# ---------- Wallet ----------
def get_user_wallet(context: ContextTypes.DEFAULT_TYPE, user_id: int) -> dict:
    today = date.today().isoformat()
    store = context.bot_data.setdefault("credits_store", {})
    rec = store.get(user_id)
    if not rec:
        rec = {"date": today, "daily": DAILY_CREDIT_LIMIT, "extra": 0}
        store[user_id] = rec
    elif rec.get("date") != today:
        rec["date"] = today
        rec["daily"] = DAILY_CREDIT_LIMIT
        rec.setdefault("extra", 0)
    return rec

def get_balance(context: ContextTypes.DEFAULT_TYPE, user_id: int) -> int:
    rec = get_user_wallet(context, user_id)
    return int(rec.get("daily", 0)) + int(rec.get("extra", 0))

def add_funds(context: ContextTypes.DEFAULT_TYPE, user_id: int, amount: int) -> int:
    rec = get_user_wallet(context, user_id)
    rec["extra"] = int(rec.get("extra", 0)) + amount
    save_persistent_data(context)
    return get_balance(context, user_id)

def deduct_funds(context: ContextTypes.DEFAULT_TYPE, user_id: int, amount: int) -> tuple[int, int]:
    rec = get_user_wallet(context, user_id)
    remaining = max(0, amount)
    removed = 0
    extra = int(rec.get("extra", 0))
    t = min(extra, remaining); rec["extra"] = extra - t; remaining -= t; removed += t
    daily = int(rec.get("daily", 0))
    t = min(daily, remaining); rec["daily"] = daily - t; remaining -= t; removed += t
    save_persistent_data(context)
    return removed, get_balance(context, user_id)

def is_reseller(context: ContextTypes.DEFAULT_TYPE, user_id: int) -> bool:
    return user_id in context.bot_data.get("reseller_users", [])

def effective_price(context: ContextTypes.DEFAULT_TYPE, user_id: int, base_price: int) -> int:
    if is_reseller(context, user_id):
        return int(round(base_price * (1 - RESELLER_DISCOUNT)))
    return base_price

# ---------- Razorpay ----------
def _rzp_headers() -> dict:
    token_bytes = f"{RAZORPAY_KEY_ID}:{RAZORPAY_KEY_SECRET}".encode("utf-8")
    b64 = base64.b64encode(token_bytes).decode("ascii")
    return {"Authorization": f"Basic {b64}", "Content-Type": "application/json"}

async def create_razorpay_qr(user_id: int, username: str | None, amount_rs: int, purpose: str) -> dict:
    amount_paise = int(amount_rs) * 100
    payload = {
        "type": "upi_qr",
        "name": f"Pay_U{user_id}_{int(time.time())}",
        "usage": "single_use",
        "fixed_amount": True,
        "payment_amount": amount_paise,
        "description": purpose,
        "close_by": int(time.time()) + 15 * 60,
        "notes": {"tg_user_id": str(user_id), "tg_username": username or "", "purpose": purpose},
    }
    timeout = aiohttp.ClientTimeout(total=15)
    try:
        async with aiohttp.ClientSession(headers=_rzp_headers(), timeout=timeout) as s:
            async with s.post(f"{RAZORPAY_API_BASE}/payments/qr_codes", json=payload) as resp:
                body = await resp.text()
                if resp.status not in (200, 201):
                    return {"error": f"HTTP {resp.status}: {body[:200]}"}
                data = json.loads(body)
                img_bytes = None
                if data.get("image_url"):
                    async with s.get(data["image_url"]) as ir:
                        if ir.status == 200:
                            img_bytes = await ir.read()
                return {"qr": data, "image_bytes": img_bytes}
    except Exception as exc:
        return {"error": str(exc)}

async def check_qr_payment(qr_id: str, expected_paise: int) -> str | None:
    if not qr_id:
        return None
    timeout = aiohttp.ClientTimeout(total=10)
    try:
        async with aiohttp.ClientSession(headers=_rzp_headers(), timeout=timeout) as s:
            async with s.get(f"{RAZORPAY_API_BASE}/payments/qr_codes/{qr_id}/payments") as resp:
                if resp.status != 200:
                    return None
                data = await resp.json()
                for item in data.get("items", []):
                    if (item.get("status") in ("captured", "authorized") and
                            int(item.get("amount", 0)) >= expected_paise):
                        return str(item.get("id") or f"qr_{qr_id}")
    except Exception:
        return None
    return None

# ---------- Keys ----------
def generate_api_key(owner_id: int, tool_key: str, plan_key: str,
                     key_name: str, owner_name: str) -> tuple[str, dict]:
    plan = API_PLANS[plan_key]
    now = datetime.now(timezone.utc)
    exp = None if plan["days"] is None else (now + timedelta(days=plan["days"])).isoformat()
    key = "vk_" + secrets.token_urlsafe(32).replace("-", "").replace("_", "")[:32]
    endpoint = TOOLS[tool_key][1]
    entry = {
        "key": key,
        "owner_id": owner_id,
        "tool_key": tool_key,
        "plan": plan_key,
        "expires_at": exp,
        "created_at": now.isoformat(),
        "active": True,
        "hits": 0,
        "key_name": key_name,
        "owner_name": owner_name,
        "url": f"https://api.vernyex.com/api/v1/{endpoint}?key={key}&query={{input}}",
    }
    return key, entry

def record_order(context: ContextTypes.DEFAULT_TYPE, user_id: int,
                 item: str, plan: str, amount: int, status: str = "paid") -> None:
    orders = context.bot_data.setdefault("orders", [])
    orders.append({
        "order_id": f"ORD-{int(time.time())}-{user_id}",
        "user_id": user_id, "item": item, "plan": plan,
        "amount": amount, "ts": int(time.time()), "status": status,
    })
    save_persistent_data(context)

def list_user_keys(context: ContextTypes.DEFAULT_TYPE, user_id: int) -> list[tuple[str, dict]]:
    return [(k, v) for k, v in context.bot_data.get("api_keys", {}).items()
            if int(v.get("owner_id", 0)) == user_id]

# ---------- Keyboards ----------
def build_main_menu() -> ReplyKeyboardMarkup:
    kb = [
        [KeyboardButton("🔌 API Shop"),      KeyboardButton("📺 How to Buy")],
        [KeyboardButton("👤 Profile"),       KeyboardButton("📦 My Orders")],
        [KeyboardButton("💰 Add Fund"),      KeyboardButton("🤝 Reseller")],
        [KeyboardButton("❓ Help"),          KeyboardButton("🎧 Support")],
    ]
    return ReplyKeyboardMarkup(kb, resize_keyboard=True)

def build_shop_inline() -> InlineKeyboardMarkup:
    tools = list(TOOLS.keys())
    rows = []
    for i in range(0, len(tools), 2):
        row = [InlineKeyboardButton(TOOLS[tools[i]][0], callback_data=f"shop:tool:{tools[i]}")]
        if i + 1 < len(tools):
            row.append(InlineKeyboardButton(TOOLS[tools[i+1]][0], callback_data=f"shop:tool:{tools[i+1]}"))
        rows.append(row)
    rows.append([InlineKeyboardButton("🔙 Back to Menu", callback_data="shop:close")])
    return InlineKeyboardMarkup(rows)

def build_plan_inline(tool_key: str) -> InlineKeyboardMarkup:
    rows = []
    for p_key, p in API_PLANS.items():
        rows.append([InlineKeyboardButton(
            f"{p['label']} — ₹{p['price']}", callback_data=f"shop:plan:{tool_key}:{p_key}"
        )])
    rows.append([InlineKeyboardButton("🔙 Back to API list", callback_data="shop:list")])
    return InlineKeyboardMarkup(rows)

def build_admin_inline() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📊 Stats",          callback_data="adm:stats"),
         InlineKeyboardButton("👥 Users",          callback_data="adm:users")],
        [InlineKeyboardButton("🔑 All Keys",       callback_data="adm:keys"),
         InlineKeyboardButton("📦 Orders",         callback_data="adm:orders")],
        [InlineKeyboardButton("🎬 Upload Buy Video", callback_data="adm:video"),
         InlineKeyboardButton("💰 Add Fund",       callback_data="adm:fund")],
        [InlineKeyboardButton("➖ Deduct Fund",    callback_data="adm:deduct"),
         InlineKeyboardButton("📢 Broadcast",      callback_data="adm:broadcast")],
        [InlineKeyboardButton("📡 Tracked URLs",   callback_data="adm:urls"),
         InlineKeyboardButton("💾 Export Data",    callback_data="adm:export")],
        [InlineKeyboardButton("📢 Force Channels", callback_data="adm:channels"),
         InlineKeyboardButton("🧹 Clear Expired",  callback_data="adm:expired")],
        [InlineKeyboardButton("❌ Close",          callback_data="adm:close")],
    ])

# ---------- Reply helpers ----------
async def reply_rich(message, text: str, reply_markup=None, parse_mode="Markdown"):
    try:
        return await message.reply_text(text[:4090], parse_mode=parse_mode, reply_markup=reply_markup)
    except Exception as exc:
        logger.warning("reply_rich fallback: %s", exc)
        try:
            return await message.reply_text(text[:4090])
        except Exception:
            return None

# ---------- Command handlers ----------
async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    if not user or not update.message:
        return
    track_chat(update, context)
    get_user_wallet(context, user.id)
    context.user_data.pop("awaiting", None)
    context.user_data.pop("selected_tool", None)
    context.user_data.pop("selected_plan", None)

    text = (
        f"👑 *{BRAND_TAG}*\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"💎 Welcome, {_safe_md(user.full_name or 'User')}!\n"
        f"💰 Wallet Balance: `{get_balance(context, user.id)}` Credits\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "🔌 *API Shop* — Buy API keys (1w / 1m / 3m / lifetime)\n"
        "📺 *How to Buy* — Watch purchase guide video\n"
        "👤 *Profile* — View your account & keys\n"
        "📦 *My Orders* — Purchase history\n"
        "💰 *Add Fund* — Top up via Razorpay QR (instant)\n"
        "🤝 *Reseller* — ₹119 one-time, 20% off all keys\n"
        "❓ *Help* & 🎧 *Support* — Assistance\n"
        f"\n👑 Admin: `{OWNER_HANDLE}`"
    )
    if user.id == ADMIN_ID:
        text += "\n\n🛡️ *Admin:* send /admin to open the admin panel"
    await reply_rich(update.message, text, reply_markup=build_main_menu())

async def profile_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    if not user or not update.message:
        return
    keys = list_user_keys(context, user.id)
    orders = [o for o in context.bot_data.get("orders", []) if o.get("user_id") == user.id]
    username_str = f"@{_safe_md(user.username)}" if user.username else "None"
    tier = "Unlimited 👑" if user.id in UNLIMITED_IDS else ("Reseller 🤝" if is_reseller(context, user.id) else "Standard 💎")
    text = (
        "👤 *Your Profile*\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"🆔 ID: `{user.id}`\n"
        f"🏷️ Username: `{username_str}`\n"
        f"💰 Wallet: `{get_balance(context, user.id)}` Credits\n"
        f"🔑 API Keys: `{len(keys)}`\n"
        f"📦 Orders: `{len(orders)}`\n"
        f"👑 Tier: `{tier}`"
    )
    await reply_rich(update.message, text)

async def orders_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    if not user or not update.message:
        return
    orders = [o for o in context.bot_data.get("orders", []) if o.get("user_id") == user.id][-15:]
    if not orders:
        await reply_rich(update.message, "📦 *No Orders Yet*\n\nVisit 🔌 API Shop to buy your first API key.")
        return
    lines = ["📦 *Your Recent Orders*", "━━━━━━━━━━━━━━━━━━━━"]
    for o in reversed(orders):
        ts = datetime.fromtimestamp(o["ts"]).strftime("%Y-%m-%d %H:%M")
        lines.append(f"`{o['order_id']}`\n  {o['item']} • {o['plan']} • ₹{o['amount']} • {o['status']} • {ts}\n")
    await reply_rich(update.message, "\n".join(lines)[:4000])

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = (
        "❓ *Help Guide*\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "1️⃣ *💰 Add Fund* → send amount → scan Razorpay QR → credits added instantly\n"
        "2️⃣ *🔌 API Shop* → pick API → pick plan → send `<key_name> <owner_name>`\n"
        "3️⃣ Bot generates your *API key* + *URL* automatically\n"
        "4️⃣ Key expires automatically when plan ends — you'll get an alert\n"
        "5️⃣ Use the URL: `https://api.vernyex.com/api/v1/<endpoint>?key=<YOUR_KEY>&query=<INPUT>`\n"
        "6️⃣ *🤝 Reseller* (₹119) unlocks 20% discount on every key purchase\n"
        f"\n🎧 Support: `{OWNER_HANDLE}`"
    )
    await reply_rich(update.message, text)

async def support_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = (
        "🎧 *Support*\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"👑 Owner: `{OWNER_HANDLE}`\n"
        "💬 DM the owner for billing, refunds, or help\n"
        "🟢 Status: *Online*"
    )
    await reply_rich(update.message, text)

async def buy_video_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    vid = context.bot_data.get("buy_video_file_id")
    if not vid:
        await reply_rich(update.message, "📺 Purchase guide video not uploaded yet. Please check back soon.")
        return
    try:
        await update.message.reply_video(
            video=vid,
            caption=(
                "📺 *How to Buy an API* — Watch the walkthrough\n"
                "1️⃣ Add Fund → 2️⃣ Open API Shop → 3️⃣ Choose plan → "
                "4️⃣ Enter key name → 5️⃣ Receive URL + key"
            ),
            parse_mode="Markdown",
        )
    except Exception as exc:
        await reply_rich(update.message, f"⚠️ Could not send video: {_safe_md(str(exc))}")

async def add_fund_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    if not user or not update.message:
        return
    context.user_data["awaiting"] = "add_fund_amount"
    msg = await reply_rich(
        update.message,
        "💰 *Add Fund*\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "Send the amount in INR (min ₹10).\n"
        "Example: `50` or `100`\n"
        "I will generate a Razorpay QR within a second ⚡",
    )
    if msg:
        schedule_auto_delete(context.bot, msg.chat_id, msg.message_id, AUTO_DELETE_LONG_SECONDS)

async def reseller_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    if not user or not update.message:
        return
    if is_reseller(context, user.id):
        await reply_rich(
            update.message,
            f"🤝✅ *You Are Already a Reseller*\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"💎 20% discount active on every API key purchase\n"
            f"👑 Support: `{OWNER_HANDLE}`"
        )
        return
    text = (
        "🤝 *Reseller Plan*\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"💵 Price: *₹{RESELLER_PRICE}* one-time\n"
        "✅ 20% discount on every API key purchase\n"
        "✅ Priority support\n"
        "✅ Unlimited key generation\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "Tap below to purchase:"
    )
    kb = InlineKeyboardMarkup([[
        InlineKeyboardButton(f"💳 Buy Reseller — ₹{RESELLER_PRICE}", callback_data="reseller:buy")
    ]])
    await reply_rich(update.message, text, reply_markup=kb)

# ---------- Shop callbacks ----------
async def shop_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not query:
        return
    await query.answer()
    data = query.data or ""
    user = update.effective_user
    if not user:
        return
    parts = data.split(":")

    if len(parts) < 2:
        return
    action = parts[1]

    if action == "close":
        try:
            await query.message.delete()
        except Exception:
            await query.edit_message_text("🔒 Shop closed.")
        return

    if action == "list":
        try:
            await query.edit_message_text(
                "🔌 *API Shop* — Choose an API:",
                reply_markup=build_shop_inline(),
                parse_mode="Markdown",
            )
        except Exception:
            pass
        return

    if action == "tool" and len(parts) >= 3:
        tool_key = parts[2]
        if tool_key not in TOOLS:
            return
        label, endpoint, param, _, _ = TOOLS[tool_key]
        text = (
            f"🔌 *{_safe_md(label)}*\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            f"📡 Endpoint: `{endpoint}`\n"
            f"🔎 Query: `{param}`\n\n"
            "Choose a plan:"
        )
        try:
            await query.edit_message_text(text, reply_markup=build_plan_inline(tool_key), parse_mode="Markdown")
        except Exception:
            pass
        return

    if action == "plan" and len(parts) >= 4:
        tool_key, plan_key = parts[2], parts[3]
        if tool_key not in TOOLS or plan_key not in API_PLANS:
            return
        plan = API_PLANS[plan_key]
        price = effective_price(context, user.id, plan["price"])
        balance = get_balance(context, user.id)

        if balance < price:
            try:
                await query.edit_message_text(
                    f"⚠️ *Insufficient Balance*\n"
                    f"Need: `₹{price}` | Have: `₹{balance}`\n\n"
                    "Please add funds first via *💰 Add Fund*, then return to the shop.",
                    reply_markup=InlineKeyboardMarkup([
                        [InlineKeyboardButton("💰 Add Fund", callback_data="shop:fund")],
                        [InlineKeyboardButton("🔙 Back", callback_data="shop:list")],
                    ]),
                    parse_mode="Markdown",
                )
            except Exception:
                pass
            return

        context.user_data["selected_tool"] = tool_key
        context.user_data["selected_plan"] = plan_key
        context.user_data["awaiting"] = "key_meta"
        try:
            await query.edit_message_text(
                f"✅ *Plan Selected*\n"
                f"━━━━━━━━━━━━━━━━━━━━\n"
                f"🔌 API: *{_safe_md(TOOLS[tool_key][0])}*\n"
                f"📅 Plan: *{plan['label']}*\n"
                f"💰 Price: *₹{price}*{' (20% reseller discount)' if price != plan['price'] else ''}\n"
                f"💳 Balance After: `₹{balance - price}`\n"
                "━━━━━━━━━━━━━━━━━━━━\n"
                "Now send me `<key_name> <owner_name>`:\n"
                "Example: `mykey shayan`",
                parse_mode="Markdown",
            )
        except Exception:
            pass
        return

    if action == "fund":
        await query.answer("Use 💰 Add Fund button in main menu", show_alert=True)
        return

# ---------- Reseller callback ----------
async def reseller_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not query:
        return
    await query.answer()
    user = update.effective_user
    if not user or query.data != "reseller:buy":
        return
    if is_reseller(context, user.id):
        await query.answer("You're already a reseller!", show_alert=True)
        return

    loading = await query.message.reply_text("⚡ Generating Razorpay QR...")
    qr_res = await create_razorpay_qr(user.id, user.username, RESELLER_PRICE, "Reseller Plan")
    try:
        await loading.delete()
    except Exception:
        pass

    if qr_res.get("error"):
        await query.message.reply_text(f"❌ QR generation failed: {_safe_md(qr_res['error'])}")
        return

    qr_data = qr_res["qr"]
    qr_id = qr_data.get("id")
    img_bytes = qr_res.get("image_bytes")
    caption = (
        f"🤝 *Reseller Plan — ₹{RESELLER_PRICE}*\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"🔖 QR ID: `{qr_id}`\n"
        "📲 Scan with any UPI app\n"
        "⚡ Activated instantly after payment\n"
        f"👑 Support: `{OWNER_HANDLE}`"
    )
    if img_bytes:
        stream = io.BytesIO(img_bytes)
        stream.name = "reseller_qr.png"
        qr_msg = await query.message.reply_photo(photo=stream, caption=caption, parse_mode="Markdown")
    else:
        qr_msg = await query.message.reply_text(caption, parse_mode="Markdown")

    asyncio.create_task(
        poll_reseller_payment(context, user.id, qr_id, qr_msg.chat_id, qr_msg.message_id)
    )

async def poll_reseller_payment(context: ContextTypes.DEFAULT_TYPE, user_id: int,
                                qr_id: str, chat_id: int, qr_msg_id: int) -> None:
    expected_paise = RESELLER_PRICE * 100
    deadline = time.time() + 15 * 60
    while time.time() < deadline:
        await asyncio.sleep(2)
        try:
            payment_id = await check_qr_payment(qr_id, expected_paise)
            if payment_id:
                processed = context.bot_data.setdefault("processed_payments", set())
                if payment_id in processed:
                    return
                processed.add(payment_id)

                resellers = context.bot_data.setdefault("reseller_users", [])
                if user_id not in resellers:
                    resellers.append(user_id)
                record_order(context, user_id, "Reseller Plan", f"₹{RESELLER_PRICE}", RESELLER_PRICE)

                try:
                    await context.bot.delete_message(chat_id=chat_id, message_id=qr_msg_id)
                except Exception:
                    pass

                await context.bot.send_message(
                    chat_id=chat_id,
                    text=(
                        "🎉 *Reseller Activated!* ✅\n"
                        "━━━━━━━━━━━━━━━━━━━━\n"
                        "You now get 20% off every API key purchase.\n"
                        f"👑 Support: `{OWNER_HANDLE}`"
                    ),
                    parse_mode="Markdown",
                )
                return
        except asyncio.CancelledError:
            return
        except Exception:
            pass

# ---------- Payment polling for Add Fund ----------
async def poll_add_fund(context: ContextTypes.DEFAULT_TYPE, user_id: int, amount_rs: int,
                        qr_id: str, chat_id: int, qr_msg_id: int) -> None:
    expected_paise = amount_rs * 100
    deadline = time.time() + 15 * 60
    while time.time() < deadline:
        await asyncio.sleep(2)
        try:
            payment_id = await check_qr_payment(qr_id, expected_paise)
            if payment_id:
                processed = context.bot_data.setdefault("processed_payments", set())
                if payment_id in processed:
                    return
                processed.add(payment_id)

                new_bal = add_funds(context, user_id, amount_rs)
                record_order(context, user_id, "Wallet Top-up", f"₹{amount_rs}", amount_rs)

                # Auto-delete QR
                try:
                    await context.bot.delete_message(chat_id=chat_id, message_id=qr_msg_id)
                except Exception:
                    pass

                await context.bot.send_message(
                    chat_id=chat_id,
                    text=(
                        "🎉 *Congratulations!* Fund Added Successfully ✅\n"
                        "━━━━━━━━━━━━━━━━━━━━\n"
                        f"💰 Amount: `₹{amount_rs}`\n"
                        f"🧾 Payment ID: `{payment_id}`\n"
                        f"💳 New Balance: `{new_bal}` Credits\n"
                        f"👑 Support: `{OWNER_HANDLE}`"
                    ),
                    parse_mode="Markdown",
                )
                return
        except asyncio.CancelledError:
            return
        except Exception as exc:
            logger.debug("Poll error: %s", exc)

# ---------- Admin panel ----------
async def admin_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    if not user or not update.message:
        return
    if user.id != ADMIN_ID:
        await reply_rich(update.message, "🔒 *Admin Only*")
        return

    keys = context.bot_data.get("api_keys", {})
    orders = context.bot_data.get("orders", [])
    users = context.bot_data.get("credits_store", {})
    total_rev = sum(o["amount"] for o in orders if o.get("status") == "paid")
    vid_status = "✅ Uploaded" if context.bot_data.get("buy_video_file_id") else "❌ Not uploaded"

    text = (
        "🛡️ *ADMIN PANEL*\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"👥 Users: `{len(users)}`\n"
        f"🔑 API Keys: `{len(keys)}`\n"
        f"📦 Orders: `{len(orders)}`\n"
        f"💰 Total Revenue: `₹{total_rev}`\n"
        f"🤝 Resellers: `{len(context.bot_data.get('reseller_users', []))}`\n"
        f"🎬 Buy Video: {vid_status}\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "Choose an action:"
    )
    await reply_rich(update.message, text, reply_markup=build_admin_inline())

async def admin_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not query:
        return
    user = update.effective_user
    if not user or user.id != ADMIN_ID:
        await query.answer("Admin only", show_alert=True)
        return
    await query.answer()
    data = query.data or ""
    if not data.startswith("adm:"):
        return
    action = data.split(":", 1)[1]

    if action == "close":
        try:
            await query.message.delete()
        except Exception:
            await query.edit_message_text("🔒 Admin panel closed.")
        return

    if action == "stats":
        keys = context.bot_data.get("api_keys", {})
        orders = context.bot_data.get("orders", [])
        users = context.bot_data.get("credits_store", {})
        total_rev = sum(o["amount"] for o in orders if o.get("status") == "paid")
        active_keys = sum(1 for k in keys.values() if k.get("active"))
        resellers = len(context.bot_data.get("reseller_users", []))
        text = (
            "📊 *System Stats*\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            f"👥 Total Users: `{len(users)}`\n"
            f"🔑 Total Keys: `{len(keys)}`\n"
            f"✅ Active Keys: `{active_keys}`\n"
            f"📦 Total Orders: `{len(orders)}`\n"
            f"💰 Total Revenue: `₹{total_rev}`\n"
            f"🤝 Resellers: `{resellers}`"
        )
        try:
            await query.edit_message_text(text, reply_markup=build_admin_inline(), parse_mode="Markdown")
        except Exception:
            pass
        return

    if action == "users":
        users = context.bot_data.get("credits_store", {})
        lines = ["👥 *Users*", "━━━━━━━━━━━━━━━━━━━━"]
        for uid, rec in list(users.items())[:50]:
            bal = int(rec.get("daily", 0)) + int(rec.get("extra", 0))
            lines.append(f"`{uid}` → `{bal}` credits")
        if not users:
            lines.append("No users yet.")
        try:
            await query.edit_message_text("\n".join(lines)[:4000], reply_markup=build_admin_inline(), parse_mode="Markdown")
        except Exception:
            pass
        return

    if action == "keys":
        keys = context.bot_data.get("api_keys", {})
        lines = ["🔑 *All API Keys*", "━━━━━━━━━━━━━━━━━━━━"]
        for k, v in list(keys.items())[:30]:
            exp = v.get("expires_at") or "never"
            state = "✅" if v.get("active") else "❌"
            lines.append(
                f"{state} `{k[:16]}...` | u:`{v.get('owner_id')}` | `{v.get('tool_key')}` | "
                f"`{v.get('plan')}` | hits:`{v.get('hits', 0)}`"
            )
        if not keys:
            lines.append("No keys yet.")
        try:
            await query.edit_message_text("\n".join(lines)[:4000], reply_markup=build_admin_inline(), parse_mode="Markdown")
        except Exception:
            pass
        return

    if action == "orders":
        orders = context.bot_data.get("orders", [])
        lines = ["📦 *All Orders*", "━━━━━━━━━━━━━━━━━━━━"]
        for o in orders[-30:]:
            ts = datetime.fromtimestamp(o["ts"]).strftime("%Y-%m-%d %H:%M")
            lines.append(f"`{o['order_id']}` | u:`{o['user_id']}` | {o['item']} | ₹{o['amount']} | {ts}")
        if not orders:
            lines.append("No orders yet.")
        try:
            await query.edit_message_text("\n".join(lines)[:4000], reply_markup=build_admin_inline(), parse_mode="Markdown")
        except Exception:
            pass
        return

    if action == "video":
        context.user_data["awaiting"] = "admin_video"
        try:
            await query.edit_message_text(
                "🎬 *Upload Buy Video*\n"
                "━━━━━━━━━━━━━━━━━━━━\n"
                "Send me the video file that explains how to buy an API.\n"
                "It will be shown to users when they tap *📺 How to Buy*.",
                parse_mode="Markdown",
            )
        except Exception:
            pass
        return

    if action == "fund":
        context.user_data["awaiting"] = "admin_fund"
        try:
            await query.edit_message_text(
                "💰 *Add Fund to User*\n"
                "━━━━━━━━━━━━━━━━━━━━\n"
                "Send `<chat_id> <amount>`\n"
                "Example: `9248817574 100`",
                parse_mode="Markdown",
            )
        except Exception:
            pass
        return

    if action == "deduct":
        context.user_data["awaiting"] = "admin_deduct"
        try:
            await query.edit_message_text(
                "➖ *Deduct Fund from User*\n"
                "━━━━━━━━━━━━━━━━━━━━\n"
                "Send `<chat_id> <amount>`",
                parse_mode="Markdown",
            )
        except Exception:
            pass
        return

    if action == "broadcast":
        context.user_data["awaiting"] = "admin_broadcast"
        try:
            await query.edit_message_text(
                "📢 *Broadcast*\n"
                "━━━━━━━━━━━━━━━━━━━━\n"
                "Send the message text. It will be sent to all users and chats.",
                parse_mode="Markdown",
            )
        except Exception:
            pass
        return

    if action == "urls":
        keys = context.bot_data.get("api_keys", {})
        lines = ["📡 *Tracked API URLs*", "━━━━━━━━━━━━━━━━━━━━"]
        for k, v in list(keys.items())[:25]:
            lines.append(
                f"🔑 `{k[:14]}...`\n"
                f"🔗 `{v.get('url', '')[:80]}`\n"
                f"👤 Owner: `{v.get('owner_id')}` | Plan: `{v.get('plan')}` | Hits: `{v.get('hits', 0)}`\n"
            )
        if not keys:
            lines.append("No URLs tracked yet.")
        try:
            await query.edit_message_text("\n".join(lines)[:4000], reply_markup=build_admin_inline(), parse_mode="Markdown")
        except Exception:
            pass
        return

    if action == "export":
        try:
            payload = {
                "credits": {str(uid): r for uid, r in context.bot_data.get("credits_store", {}).items()},
                "api_keys": context.bot_data.get("api_keys", {}),
                "orders": context.bot_data.get("orders", []),
                "reseller_users": context.bot_data.get("reseller_users", []),
            }
            raw = json.dumps(payload, indent=2, ensure_ascii=False)
            stream = io.BytesIO(raw.encode("utf-8"))
            stream.name = "vernyex_export.json"
            await query.message.reply_document(document=stream, caption="📦 Full data export")
        except Exception as exc:
            try:
                await query.edit_message_text(f"❌ Export failed: {_safe_md(str(exc))}")
            except Exception:
                pass
        return

    if action == "channels":
        context.user_data["awaiting"] = "admin_channel"
        ch = context.bot_data.get("force_channels", [])
        text = "📢 *Force-Join Channels*\n━━━━━━━━━━━━━━━━━━━━\n"
        if ch:
            for i, c in enumerate(ch, 1):
                text += f"{i}. `{c}`\n"
        else:
            text += "None configured.\n"
        text += "\nSend a new channel `@name` or `-100...` to add."
        try:
            await query.edit_message_text(text, parse_mode="Markdown")
        except Exception:
            pass
        return

    if action == "expired":
        now = datetime.now(timezone.utc)
        keys = context.bot_data.get("api_keys", {})
        removed = 0
        for k, v in keys.items():
            exp = v.get("expires_at")
            if exp and v.get("active"):
                try:
                    if datetime.fromisoformat(exp) <= now:
                        v["active"] = False
                        removed += 1
                except Exception:
                    pass
        save_persistent_data(context)
        try:
            await query.edit_message_text(
                f"🧹 *Cleanup Complete*\n"
                f"Deactivated `{removed}` expired keys.\n"
                f"Total keys: `{len(keys)}`",
                reply_markup=build_admin_inline(),
                parse_mode="Markdown",
            )
        except Exception:
            pass
        return

    try:
        await query.edit_message_text("Unknown action.", reply_markup=build_admin_inline())
    except Exception:
        pass

# ---------- Text handler ----------
async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.message.text:
        return
    text = update.message.text.strip()
    user = update.effective_user
    if not user:
        return
    track_chat(update, context)

    # Menu buttons
    if text == "🔌 API Shop":
        await update.message.reply_text(
            "🔌 *API Shop* — Choose an API:",
            reply_markup=build_shop_inline(),
            parse_mode="Markdown",
        )
        return
    if text == "📺 How to Buy":
        await buy_video_cmd(update, context)
        return
    if text == "👤 Profile":
        await profile_cmd(update, context)
        return
    if text == "📦 My Orders":
        await orders_cmd(update, context)
        return
    if text == "💰 Add Fund":
        await add_fund_cmd(update, context)
        return
    if text == "🤝 Reseller":
        await reseller_cmd(update, context)
        return
    if text == "❓ Help":
        await help_cmd(update, context)
        return
    if text == "🎧 Support":
        await support_cmd(update, context)
        return

    awaiting = context.user_data.get("awaiting")

    # --- Add Fund flow ---
    if awaiting == "add_fund_amount":
        try:
            amt = int(text)
            if amt < 10 or amt > 100000:
                raise ValueError
        except Exception:
            await reply_rich(update.message, "⚠️ Send a valid number between 10 and 100000.")
            return
        context.user_data["awaiting"] = None

        loading = await reply_rich(update.message, "⚡ Generating Razorpay QR...")
        qr_res = await create_razorpay_qr(user.id, user.username, amt, f"Wallet Top-up ₹{amt}")
        if loading:
            try:
                await loading.delete()
            except Exception:
                pass

        if qr_res.get("error"):
            await reply_rich(update.message, f"❌ QR generation failed: `{_safe_md(qr_res['error'])}`")
            return

        qr_data = qr_res["qr"]
        qr_id = qr_data.get("id")
        img_bytes = qr_res.get("image_bytes")
        caption = (
            f"💳 *Razorpay QR — ₹{amt}*\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            f"🔖 QR ID: `{qr_id}`\n"
            "📲 Scan with any UPI app\n"
            "⚡ Credits added automatically after payment\n"
            f"👑 Support: `{OWNER_HANDLE}`"
        )
        if img_bytes:
            stream = io.BytesIO(img_bytes)
            stream.name = "razorpay_qr.png"
            qr_msg = await update.message.reply_photo(photo=stream, caption=caption, parse_mode="Markdown")
        else:
            qr_msg = await update.message.reply_text(caption, parse_mode="Markdown")

        asyncio.create_task(
            poll_add_fund(context, user.id, amt, qr_id, qr_msg.chat_id, qr_msg.message_id)
        )
        return

    # --- Key meta flow ---
    if awaiting == "key_meta":
        tool_key = context.user_data.get("selected_tool")
        plan_key = context.user_data.get("selected_plan")
        if not tool_key or not plan_key:
            context.user_data["awaiting"] = None
            await reply_rich(update.message, "⚠️ Session expired. Please start again from the API Shop.")
            return
        parts = text.split()
        if len(parts) < 2:
            await reply_rich(update.message, "⚠️ Send `<key_name> <owner_name>` (e.g., `mykey shayan`).")
            return
        key_name = parts[0][:32]
        owner_name = " ".join(parts[1:])[:64]

        plan = API_PLANS[plan_key]
        price = effective_price(context, user.id, plan["price"])
        balance = get_balance(context, user.id)
        if balance < price:
            context.user_data["awaiting"] = None
            await reply_rich(update.message, f"⚠️ Insufficient balance. Need ₹{price}, have ₹{balance}.")
            return

        deduct_funds(context, user.id, price)
        key, entry = generate_api_key(user.id, tool_key, plan_key, key_name, owner_name)
        context.bot_data.setdefault("api_keys", {})[key] = entry
        record_order(context, user.id, TOOLS[tool_key][0], API_PLANS[plan_key]["label"], price)

        context.user_data["awaiting"] = None
        context.user_data.pop("selected_tool", None)
        context.user_data.pop("selected_plan", None)

        exp_txt = "Never (Lifetime)" if not entry["expires_at"] else entry["expires_at"]
        reply_text = (
            f"🎉 *API Key Generated!* ✅\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            f"🔑 Key: `{key}`\n"
            f"🔌 API: *{_safe_md(TOOLS[tool_key][0])}*\n"
            f"📅 Plan: *{API_PLANS[plan_key]['label']}*\n"
            f"⏳ Expires: `{exp_txt}`\n"
            f"👤 Owner: `{_safe_md(owner_name)}`\n"
            f"💰 Paid: `₹{price}` | New Balance: `{get_balance(context, user.id)}`\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            f"🔗 *Your URL:*\n`{entry['url']}`\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "⚠️ Save this key — it won't be shown again!"
        )
        await reply_rich(update.message, reply_text)

        # Notify admin
        try:
            await context.bot.send_message(
                chat_id=ADMIN_ID,
                text=(
                    f"🔔 *New API Key Sold*\n"
                    f"👤 User: `{user.id}` (`@{_safe_md(user.username)}`)\n"
                    f"🔌 API: `{tool_key}` | Plan: `{plan_key}`\n"
                    f"🔑 Key: `{key[:16]}...`\n"
                    f"💰 ₹{price}"
                ),
                parse_mode="Markdown",
            )
        except Exception:
            pass
        return

    # --- Admin fund ---
    if awaiting == "admin_fund":
        try:
            uid_s, amt_s = text.split()
            uid, amt = int(uid_s), int(amt_s)
        except Exception:
            await reply_rich(update.message, "⚠️ Send `<chat_id> <amount>`")
            return
        new_bal = add_funds(context, uid, amt)
        record_order(context, uid, "Admin Credit", f"₹{amt}", amt)
        context.user_data["awaiting"] = None
        await reply_rich(update.message, f"✅ Added ₹{amt} to `{uid}`. New balance: `{new_bal}`")
        try:
            await context.bot.send_message(
                chat_id=uid,
                text=f"🎉 *Funds Added*\n💰 +₹{amt} added by admin\n🧾 New balance: `{new_bal}`",
                parse_mode="Markdown",
            )
        except Exception:
            pass
        return

    # --- Admin deduct ---
    if awaiting == "admin_deduct":
        try:
            uid_s, amt_s = text.split()
            uid, amt = int(uid_s), int(amt_s)
        except Exception:
            await reply_rich(update.message, "⚠️ Send `<chat_id> <amount>`")
            return
        removed, new_bal = deduct_funds(context, uid, amt)
        context.user_data["awaiting"] = None
        await reply_rich(update.message, f"✅ Deducted ₹{removed} from `{uid}`. New balance: `{new_bal}`")
        return

    # --- Admin broadcast ---
    if awaiting == "admin_broadcast":
        context.user_data["awaiting"] = None
        chats = set(context.bot_data.get("known_chats", set())) | set(context.bot_data.get("credits_store", {}).keys())
        sent = 0
        failed = 0
        for cid in chats:
            try:
                await context.bot.send_message(
                    chat_id=int(cid),
                    text=f"📢 *Announcement*\n\n{_safe_md(text)}",
                    parse_mode="Markdown",
                )
                sent += 1
                await asyncio.sleep(0.05)
            except Exception:
                failed += 1
        await reply_rich(update.message, f"📢 Broadcast done. Sent: {sent} | Failed: {failed}")
        return

    # --- Admin channel ---
    if awaiting == "admin_channel":
        context.user_data["awaiting"] = None
        ch = text.strip()
        if ch not in context.bot_data.setdefault("force_channels", []):
            context.bot_data["force_channels"].append(ch)
            save_persistent_data(context)
        await reply_rich(update.message, f"✅ Channel `{ch}` added to force-join list.")
        return

    # --- Admin video awaiting (user sent text instead of video) ---
    if awaiting == "admin_video":
        await reply_rich(update.message, "⚠️ Please send a *video* file (MP4), not text.")
        return

    # Fallback
    await reply_rich(update.message, "🤖 Please use the menu buttons or send /start to begin.")

# ---------- Media handler ----------
async def media_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    user = update.effective_user
    if not user or user.id != ADMIN_ID:
        return
    awaiting = context.user_data.get("awaiting")
    if awaiting != "admin_video":
        return
    vid = update.message.video
    if not vid:
        await reply_rich(update.message, "⚠️ Please send a video file (MP4).")
        return
    context.bot_data["buy_video_file_id"] = vid.file_id
    save_persistent_data(context)
    context.user_data["awaiting"] = None
    await reply_rich(
        update.message,
        "✅ *Buy Video Uploaded Successfully!*\n"
        "Users will now see it when they tap *📺 How to Buy*."
    )

# ---------- Track chat ----------
def track_chat(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat = update.effective_chat
    if chat:
        known = context.bot_data.setdefault("known_chats", set())
        if chat.id not in known:
            known.add(chat.id)

# ---------- Expiry watcher ----------
async def expiry_watcher(app) -> None:
    while True:
        await asyncio.sleep(300)
        try:
            now = datetime.now(timezone.utc)
            keys = app.bot_data.get("api_keys", {})
            changed = False
            for k, v in keys.items():
                exp = v.get("expires_at")
                if exp and v.get("active"):
                    try:
                        if datetime.fromisoformat(exp) <= now:
                            v["active"] = False
                            changed = True
                            try:
                                label = TOOLS.get(v.get("tool_key"), ("Unknown",))[0]
                                await app.bot.send_message(
                                    chat_id=int(v.get("owner_id", 0)),
                                    text=(
                                        f"⚠️ *API Key Expired*\n"
                                        f"Key `{k[:16]}...` for *{_safe_md(label)}* has expired.\n"
                                        "Renew from the API Shop to continue using this API."
                                    ),
                                    parse_mode="Markdown",
                                )
                            except Exception:
                                pass
                    except Exception:
                        pass
            if changed:
                try:
                    payload = {
                        "credits": {str(uid): r for uid, r in app.bot_data.get("credits_store", {}).items()},
                        "processed_payments": list(app.bot_data.get("processed_payments", set())),
                        "force_channels": list(app.bot_data.get("force_channels", [])),
                        "known_chats": list(app.bot_data.get("known_chats", set())),
                        "cloned_bots": app.bot_data.get("cloned_bots", {}),
                        "verified_contacts": app.bot_data.get("verified_contacts", {}),
                        "api_keys": keys,
                        "orders": app.bot_data.get("orders", []),
                        "reseller_users": list(app.bot_data.get("reseller_users", [])),
                        "buy_video_file_id": app.bot_data.get("buy_video_file_id"),
                        "log_group_id": app.bot_data.get("log_group_id"),
                        "clone_bio": str(app.bot_data.get("clone_bio", "")),
                        "clone_description": str(app.bot_data.get("clone_description", "")),
                        "welcome_config": app.bot_data.get("welcome_config", _default_event_config(DEFAULT_WELCOME_PROMPT)),
                        "leave_config": app.bot_data.get("leave_config", _default_event_config(DEFAULT_LEAVE_PROMPT)),
                    }
                    _atomic_write_json(DATA_FILE_PATH, payload)
                except Exception:
                    pass
        except asyncio.CancelledError:
            return
        except Exception as exc:
            logger.warning("Watcher error: %s", exc)

# ---------- Command shortcuts ----------
async def shop_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    await update.message.reply_text(
        "🔌 *API Shop* — Choose an API:",
        reply_markup=build_shop_inline(),
        parse_mode="Markdown",
    )

async def fund_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await add_fund_cmd(update, context)

# ---------- Main ----------
async def post_init(app) -> None:
    try:
        await app.bot.set_my_commands([
            BotCommand("start",   "Start the bot"),
            BotCommand("shop",    "API Shop"),
            BotCommand("profile", "Profile"),
            BotCommand("orders",  "My Orders"),
            BotCommand("fund",    "Add Fund"),
            BotCommand("help",    "Help"),
            BotCommand("admin",   "Admin panel"),
        ])
        await app.bot.set_chat_menu_button(menu_button=MenuButtonCommands())
    except Exception as exc:
        logger.warning("post_init: %s", exc)
    asyncio.create_task(expiry_watcher(app))

async def main() -> None:
    app = ApplicationBuilder().token(BOT_TOKEN).post_init(post_init).build()

    # Load persistent data into bot_data
    data = load_persistent_data()
    app.bot_data["credits_store"]      = {int(k): v for k, v in data.get("credits", {}).items()}
    app.bot_data["processed_payments"] = set(data.get("processed_payments", []))
    app.bot_data["force_channels"]     = data.get("force_channels", [])
    app.bot_data["known_chats"]        = set(data.get("known_chats", []))
    app.bot_data["cloned_bots"]        = data.get("cloned_bots", {})
    app.bot_data["verified_contacts"]  = data.get("verified_contacts", {})
    app.bot_data["api_keys"]           = data.get("api_keys", {})
    app.bot_data["orders"]             = data.get("orders", [])
    app.bot_data["reseller_users"]     = data.get("reseller_users", [])
    app.bot_data["buy_video_file_id"]  = data.get("buy_video_file_id")
    app.bot_data["log_group_id"]       = data.get("log_group_id")
    app.bot_data["clone_bio"]          = data.get("clone_bio", "")
    app.bot_data["clone_description"]  = data.get("clone_description", "")
    app.bot_data["welcome_config"]     = data.get("welcome_config", _default_event_config(DEFAULT_WELCOME_PROMPT))
    app.bot_data["leave_config"]       = data.get("leave_config", _default_event_config(DEFAULT_LEAVE_PROMPT))

    # Commands
    app.add_handler(CommandHandler("start",   start_cmd))
    app.add_handler(CommandHandler("shop",    shop_cmd))
    app.add_handler(CommandHandler("profile", profile_cmd))
    app.add_handler(CommandHandler("orders",  orders_cmd))
    app.add_handler(CommandHandler("fund",    fund_cmd))
    app.add_handler(CommandHandler("help",    help_cmd))
    app.add_handler(CommandHandler("admin",   admin_cmd))

    # Callbacks (order matters)
    app.add_handler(CallbackQueryHandler(shop_callback,     pattern=r"^shop:"))
    app.add_handler(CallbackQueryHandler(reseller_callback, pattern=r"^reseller:buy$"))
    app.add_handler(CallbackQueryHandler(admin_callback,    pattern=r"^adm:"))

    # Media (admin video upload)
    app.add_handler(MessageHandler(filters.VIDEO, media_handler))

    # Text (must be last)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_handler))

    logger.info("VERNEX Bot starting...")
    await app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    asyncio.run(main())
