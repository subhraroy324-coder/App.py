# ============================================================
#  SHAYAN_EXPLORER · OSINT API MARKETPLACE & WEB STORE (v14)
#  Public Storefront (/) · Live API Status (/api)
#  Admin Panel (/admin & /api/admin) · FamPay Gateway
#  Auto-Reseller 30d · Fixed Telegram Bot Poller & Callbacks
# ============================================================

import os
import sqlite3
import secrets
import requests
import threading
import time
import re
import json
from datetime import datetime, timezone, timedelta
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash
from flask import Flask, request, jsonify, session, redirect, Response, has_request_context

try:
    import fcntl
except ImportError:
    fcntl = None

# ----------------------------- CONFIG -----------------------------
APP_DIR = os.path.dirname(os.path.abspath(__file__))


def _resolve_db_path():
    env_path = os.environ.get("DB_PATH")
    if env_path:
        return env_path
    if os.path.isdir("/data"):
        return "/data/osint.db"
    if os.environ.get("VERCEL"):
        return "/tmp/osint.db"
    return os.path.join(APP_DIR, "osint.db")


DB_PATH = _resolve_db_path()
try:
    d = os.path.dirname(DB_PATH)
    if d:
        os.makedirs(d, exist_ok=True)
except Exception:
    pass

ADMIN_USER = os.environ.get("ADMIN_USER", "vernex")
ADMIN_PASS = os.environ.get("ADMIN_PASS", "vernex@16vx")
SECRET_KEY = os.environ.get("SECRET_KEY", "shayan-explorer-super-secret-key")

UPSTREAM_BASE = os.environ.get("UPSTREAM_BASE", "https://ftosint.world/api").rstrip("/")
UPSTREAM_KEY = os.environ.get("UPSTREAM_KEY", "explorer16")
MUSIC_API_BASE = os.environ.get(
    "MUSIC_API_BASE", "https://music-downoader-api.froxtdevil.workers.dev"
).rstrip("/")

BRAND = os.environ.get("BRAND", "SHAYAN_EXPLORER")
TELEGRAM_CONTACT = os.environ.get("TELEGRAM_CONTACT", "asgardx5").strip().lstrip("@")
TELEGRAM_URL = f"https://t.me/{TELEGRAM_CONTACT}"

# Default FamPay Gateway API Key (override with FAMPAY_API_KEY env var or Admin Settings)
DEFAULT_FAMPAY_API_KEY = os.environ.get(
    "FAMPAY_API_KEY", "fam_4931e418dd77ad299762d65f7f6c9a5e525db6d7"
)

FAMPAY_BASE = "https://famgateway.in"

app = Flask(__name__)
app.secret_key = SECRET_KEY
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    JSON_SORT_KEYS=False,
)

# ----------------------------- PRICE TIERS ------------------------
DEFAULT_PLAN_PRICES = {
    "basic":   (19, 49, 99, 220,  650),
    "phone":   (19, 79, 120, 300,  900),
    "kyc":     (25, 80, 200, 500, 1500),
    "vehicle": (20, 60, 150, 380, 1200),
    "upi":     (18, 55, 135, 340, 1000),
    "social":  (12, 40, 100, 250,  750),
    "utility": ( 9, 25,  60, 150,  450),
    "special": (10, 30,  80, 200,  600),
}

TIER_META = {
    "basic":   {"label": "Core Lookups",       "icon": "🔍", "order": 1},
    "phone":   {"label": "Phone & Telecom",    "icon": "📱", "order": 2},
    "kyc":     {"label": "KYC & Tax",          "icon": "🪪", "order": 3},
    "vehicle": {"label": "Vehicle & RC",       "icon": "🚗", "order": 4},
    "upi":     {"label": "UPI & Device",       "icon": "💸", "order": 5},
    "social":  {"label": "Social & Gaming",    "icon": "🌐", "order": 6},
    "utility": {"label": "Utilities & Network","icon": "🛠️", "order": 7},
    "special": {"label": "Special APIs",       "icon": "⚡", "order": 8},
}

TOOL_TIER = {
    "pk": "phone", "number": "basic", "name": "basic",
    "aadhar": "kyc", "adharfamily": "kyc", "upi": "upi",
    "numtoupi": "phone", "pan": "kyc", "vehicle": "vehicle",
    "veh2num": "vehicle", "challan": "vehicle", "bomber": "special",
    "adv": "basic", "paytm": "basic", "imei": "upi",
    "calltracer": "basic", "ifsc": "utility", "pincode": "utility",
    "ip": "utility", "ff": "social", "bgmi": "social",
    "snap": "social", "email": "utility", "git": "social",
    "insta": "social", "tg": "social", "tgidinfo": "social",
    "numleak": "basic", "voter": "kyc", "num2pic": "phone",
    "name2gstin": "kyc", "panadv": "kyc", "gstreturns": "kyc",
    "gstin2pan": "kyc", "fastag": "vehicle", "rcpdf": "vehicle",
    "num2veh": "phone", "rcchip": "vehicle", "veh2": "vehicle",
    "pantogstin": "kyc", "music": "special",
}

TOOL_EMOJI = {
    "pk": "📞", "number": "📱", "name": "🔍", "aadhar": "🪪",
    "adharfamily": "👨‍👩‍👧‍👦", "upi": "💸", "numtoupi": "🔄", "pan": "💳",
    "vehicle": "🚗", "veh2num": "🔢", "challan": "🚨", "bomber": "💣",
    "adv": "🕵️", "paytm": "💙", "imei": "📲", "calltracer": "📡",
    "ifsc": "🏦", "pincode": "📮", "ip": "🌐", "ff": "🔥",
    "bgmi": "🎯", "snap": "👻", "email": "📧", "git": "🐙",
    "insta": "📸", "tg": "✈️", "tgidinfo": "🆔", "numleak": "🕳️",
    "voter": "🗳️", "num2pic": "🖼️", "name2gstin": "🧾", "panadv": "🛡️",
    "gstreturns": "📊", "gstin2pan": "🔁", "fastag": "🛣️", "rcpdf": "📄",
    "num2veh": "🚘", "rcchip": "🔩", "veh2": "🏎️", "pantogstin": "📑",
    "music": "🎵",
}

# ----------------------------- TOOLS ------------------------------
TOOLS = [
    {"id": "pk",          "label": "Phone Lookup (PK)",   "params": ["num"],                      "path": "pk"},
    {"id": "number",      "label": "Number Lookup",       "params": ["num"],                      "path": "number"},
    {"id": "name",        "label": "Name Lookup",         "params": ["name"],                     "path": "name"},
    {"id": "aadhar",      "label": "Aadhaar Info",        "params": ["num"],                      "path": "aadhar"},
    {"id": "adharfamily", "label": "Aadhaar Family",      "params": ["num"],                      "path": "adharfamily"},
    {"id": "upi",         "label": "UPI Info",            "params": ["upi"],                      "path": "upi"},
    {"id": "numtoupi",    "label": "Number → UPI",        "params": ["num"],                      "path": "numtoupi"},
    {"id": "pan",         "label": "PAN Info",            "params": ["pan"],                      "path": "pan"},
    {"id": "vehicle",     "label": "Vehicle Info",        "params": ["vehicle"],                  "path": "vehicle"},
    {"id": "veh2num",     "label": "Vehicle → Number",    "params": ["vehicle"],                  "path": "veh2num"},
    {"id": "challan",     "label": "Vehicle Challan",     "params": ["vehicle"],                  "path": "challan"},
    {"id": "bomber",      "label": "SMS Bomber",          "params": ["number", "counter"],        "path": "bomber"},
    {"id": "adv",         "label": "Advanced Lookup",     "params": ["num"],                      "path": "adv"},
    {"id": "paytm",       "label": "Paytm Info",          "params": ["num"],                      "path": "paytm"},
    {"id": "imei",        "label": "IMEI Info",           "params": ["imei"],                     "path": "imei"},
    {"id": "calltracer",  "label": "Call Tracer",         "params": ["num"],                      "path": "calltracer"},
    {"id": "ifsc",        "label": "IFSC Info",           "params": ["ifsc"],                     "path": "ifsc"},
    {"id": "pincode",     "label": "Pincode Info",        "params": ["pin"],                      "path": "pincode"},
    {"id": "ip",          "label": "IP Info",             "params": ["ip"],                       "path": "ip"},
    {"id": "ff",          "label": "Free Fire Info",      "params": ["uid"],                      "path": "ff"},
    {"id": "bgmi",        "label": "BGMI Info",           "params": ["uid"],                      "path": "bgmi"},
    {"id": "snap",        "label": "Snapchat Info",       "params": ["username"],                 "path": "snap"},
    {"id": "email",       "label": "Email → Info",        "params": ["email"],                    "path": "email"},
    {"id": "git",         "label": "GitHub Lookup",       "params": ["username"],                 "path": "git"},
    {"id": "insta",       "label": "Instagram Info",      "params": ["username"],                 "path": "insta"},
    {"id": "tg",          "label": "Telegram Username",   "params": ["info"],                     "path": "tg"},
    {"id": "tgidinfo",    "label": "Telegram ID → Num",   "params": ["id"],                       "path": "tgidinfo"},
    {"id": "numleak",     "label": "Number Leak Check",   "params": ["num"],                      "path": "numleak"},
    {"id": "voter",       "label": "Voter ID Lookup",     "params": ["id"],                       "path": "voter"},
    {"id": "num2pic",     "label": "Number → Picture",    "params": ["number"],                   "path": "num2pic"},
    {"id": "name2gstin",  "label": "Name → GSTIN",        "params": ["name"],                     "path": "name2gstin"},
    {"id": "panadv",      "label": "PAN Advanced",        "params": ["pan"],                      "path": "panadv"},
    {"id": "gstreturns",  "label": "GST Returns",         "params": ["gstin", "financial_year"],  "path": "gstreturns"},
    {"id": "gstin2pan",   "label": "GSTIN → PAN",         "params": ["gstin"],                    "path": "gstin2pan"},
    {"id": "fastag",      "label": "FASTag Info",         "params": ["vehicle"],                  "path": "fastag"},
    {"id": "rcpdf",       "label": "RC PDF",              "params": ["vehicle"],                  "path": "rcpdf"},
    {"id": "num2veh",     "label": "Number → Vehicle",    "params": ["num"],                      "path": "num2veh"},
    {"id": "rcchip",      "label": "RC Chip Info",        "params": ["vehicle"],                  "path": "rcchip"},
    {"id": "veh2",        "label": "Vehicle Info v2",     "params": ["vehicle"],                  "path": "veh2"},
    {"id": "pantogstin",  "label": "PAN → GSTIN",         "params": ["pan"],                      "path": "pantogstin"},
    {"id": "music",       "label": "Music Downloader",    "params": ["song"],                     "path": "__MUSIC__"},
]
for _t in TOOLS:
    _t["emoji"] = TOOL_EMOJI.get(_t["id"], "📦")
    _t["tier"] = TOOL_TIER.get(_t["id"], "basic")

TOOL_MAP = {t["id"]: t for t in TOOLS}
TOTAL_TOOLS = len(TOOLS)

PLAN_DAYS = {"1d": 1, "1w": 7, "1m": 30, "3m": 90, "lt": 36500}
PLAN_LABEL = {"1d": "1 Day", "1w": "1 Week", "1m": "1 Month", "3m": "3 Months", "lt": "Lifetime"}
PLAN_COL = {"1d": "price_1d", "1w": "price_1w", "1m": "price_1m", "3m": "price_3m", "lt": "price_lt"}

# Complete HTTP & API Error Code Reference (served to storefront & /api)
ERROR_CODES = [
    {
        "code": 200, "tag": "OK", "level": "ok",
        "title": "Request Successful",
        "meaning": "The API request succeeded, your key was valid, quota was available, and the JSON or binary payload was returned.",
        "cause": "Valid API key, active plan, correct query parameters, upstream responded normally.",
        "fix": "No action needed. Your key counter increments by 1 for each successful request.",
        "sample": '{"status": "success", "by": "SHAYAN_EXPLORER", "data": { ... }}'
    },
    {
        "code": 400, "tag": "BAD_REQUEST", "level": "warn",
        "title": "Missing or Invalid Parameter",
        "meaning": "One or more required query parameters were missing or empty in your request URL.",
        "cause": "Forgetting parameters like ?num=, ?vehicle=, ?pan=, or passing blank values.",
        "fix": "Check the endpoint documentation on this page and pass every required query parameter as non-empty text.",
        "sample": '{"ok": false, "error": "Missing parameter \'num\'"}'
    },
    {
        "code": 401, "tag": "MISSING / INVALID", "level": "err",
        "title": "Unauthorized — Missing or Invalid API Key",
        "meaning": "No API key was supplied (error: 'missing'), or the key does not exist in our system (error: 'invalid').",
        "cause": "Forgot ?key=YOUR_KEY, typo in key string, extra spaces, or deleted key.",
        "fix": "Copy your exact FT-... key from My Keys on the website or /orders in the Telegram bot.",
        "sample": '{"ok": false, "error": "invalid", "title": "❌ Invalid API Key", "message": "The API key you provided does not exist."}'
    },
    {
        "code": 403, "tag": "SUSPENDED / EXPIRED / FORBIDDEN", "level": "err",
        "title": "Forbidden — Access Denied",
        "meaning": "Your key exists, but cannot access this endpoint. Returned for three reasons: 'suspended' (paused by you or admin), 'expired' (plan duration ended), or 'forbidden' (key is not authorized for this tool).",
        "cause": "Key stopped via Orders page, validity window elapsed, or calling a different tool than purchased.",
        "fix": "Resume stopped keys in My Keys, renew expired keys by purchasing a new plan, or buy a plan matching the endpoint.",
        "sample": '{"ok": false, "error": "expired", "title": "⛔ Key Expired", "message": "Expired on 25 Dec 2026 00:00 UTC."}'
    },
    {
        "code": 404, "tag": "NOT_FOUND", "level": "warn",
        "title": "Endpoint Not Found",
        "meaning": "The requested URL path under /api/<endpoint> does not match any supported API tool.",
        "cause": "Typo in endpoint slug (e.g., /api/phone instead of /api/number) or trailing unexpected path segments.",
        "fix": "Check the valid_endpoints array in the response or browse the live /api directory for exact paths.",
        "sample": '{"ok": false, "error": "Unknown endpoint", "message": "Endpoint \'/api/xyz\' not found.", "valid_endpoints": ["pk", "number", ...]}'
    },
    {
        "code": 409, "tag": "CONFLICT", "level": "warn",
        "title": "Duplicate Resource Conflict",
        "meaning": "Returned on account creation or key generation when a username or custom API key already exists.",
        "cause": "Trying to register an existing username or reuse a custom key identifier.",
        "fix": "Choose a unique username or leave the API key blank to auto-generate a unique FT-... key.",
        "sample": '{"ok": false, "error": "Username already taken"}'
    },
    {
        "code": 429, "tag": "LIMIT_REACHED", "level": "warn",
        "title": "Too Many Requests — Quota Exhausted",
        "meaning": "Your API key has consumed its full request limit (default 5,000 requests per purchased plan).",
        "cause": "req_count reached req_limit for the key.",
        "fix": "Purchase a fresh API key from the Shop, or contact support to reset/upgrade your quota.",
        "sample": '{"ok": false, "error": "limit", "title": "📊 Request Limit Reached", "message": "Used 5000/5000 requests."}'
    },
    {
        "code": 500, "tag": "INTERNAL_ERROR", "level": "err",
        "title": "Internal Server Error",
        "meaning": "An unexpected runtime error occurred inside the server while handling the request.",
        "cause": "Transient database lock, malformed upstream JSON, or unexpected configuration error.",
        "fix": "Wait a few seconds and retry. If the error persists, notify support with the timestamp and endpoint.",
        "sample": '{"ok": false, "error": "Internal server error"}'
    },
    {
        "code": 502, "tag": "BAD_GATEWAY", "level": "err",
        "title": "Upstream Provider Error",
        "meaning": "Our gateway could not establish a valid connection with the upstream API provider.",
        "cause": "Upstream host outage, DNS issue, or connection reset.",
        "fix": "Retry with exponential backoff (2s, 5s, 10s). Check /api to confirm live operational status.",
        "sample": '{"ok": false, "error": "Upstream error: Connection reset"}'
    },
    {
        "code": 503, "tag": "MAINTENANCE", "level": "maint",
        "title": "Service or API Under Maintenance",
        "meaning": "Either the entire marketplace is in global maintenance mode, or the specific API tool you called is toggled to Under Maintenance by the admin.",
        "cause": "Scheduled upgrade, provider switch, or hotfix in progress.",
        "fix": "Check live status boxes on / or /api. Calls resume automatically when maintenance is turned off.",
        "sample": '{"ok": false, "error": "API \'PAN Info\' is under maintenance"}'
    },
    {
        "code": 504, "tag": "GATEWAY_TIMEOUT", "level": "err",
        "title": "Upstream Timeout (45s)",
        "meaning": "The upstream API did not respond within the 45-second timeout window.",
        "cause": "Slow upstream lookup, heavy traffic, or temporary provider lag.",
        "fix": "Retry after a short delay. Your request count is NOT deducted on timeouts.",
        "sample": '{"ok": false, "error": "Upstream timeout"}'
    },
]

# ----------------------------- DB HELPERS ------------------------
def _conn():
    c = sqlite3.connect(DB_PATH, timeout=30)
    c.row_factory = sqlite3.Row
    return c


def db_fetch(sql, args=()):
    c = _conn()
    try:
        return [dict(r) for r in c.execute(sql, args).fetchall()]
    finally:
        c.close()


def db_one(sql, args=()):
    rows = db_fetch(sql, args)
    return rows[0] if rows else None


def db_write(sql, args=()):
    c = _conn()
    try:
        cur = c.execute(sql, args)
        c.commit()
        return cur.lastrowid
    finally:
        c.close()


def now_utc():
    return datetime.now(timezone.utc)


def iso(dt):
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


def parse_iso(s):
    if not s:
        return None
    try:
        s = str(s).replace("Z", "+00:00").strip()
        d = datetime.fromisoformat(s)
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)
        return d.astimezone(timezone.utc)
    except Exception:
        try:
            ms = float(s)
            return datetime.fromtimestamp(ms / 1000.0, tz=timezone.utc)
        except Exception:
            return None


def ms_to_iso(ms):
    try:
        return iso(datetime.fromtimestamp(float(ms) / 1000.0, tz=timezone.utc))
    except Exception:
        return None


def humanize_expiry(exp):
    if not exp:
        return "never"
    delta = (exp - now_utc()).total_seconds()
    if delta <= 0:
        secs = int(-delta)
        if secs < 60:
            return f"expired {secs}s ago"
        if secs < 3600:
            return f"expired {secs // 60}m ago"
        if secs < 86400:
            return f"expired {secs // 3600}h ago"
        return f"expired {secs // 86400}d ago"
    secs = int(delta)
    if secs < 60:
        return f"in {secs}s"
    if secs < 3600:
        return f"in {secs // 60}m"
    if secs < 86400:
        return f"in {secs // 3600}h"
    return f"in {secs // 86400}d"


def parse_duration(s):
    if not s:
        return None
    s = str(s).strip().lower()
    m = re.fullmatch(r"(\d+)\s*([smhdwy])", s)
    if not m:
        return None
    n = int(m.group(1))
    unit = m.group(2)
    if unit == "s":
        return timedelta(seconds=n)
    if unit == "m":
        return timedelta(minutes=n)
    if unit == "h":
        return timedelta(hours=n)
    if unit == "d":
        return timedelta(days=n)
    if unit == "w":
        return timedelta(weeks=n)
    if unit == "y":
        return timedelta(days=365 * n)
    return None


# ----------------------------- SETTINGS --------------------------
def get_setting(key, default=""):
    row = db_one("SELECT value FROM settings WHERE key = ?", (key,))
    return row["value"] if row else default


def set_setting(key, value):
    db_write(
        "INSERT INTO settings(key,value) VALUES(?,?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (key, value if value is not None else ""),
    )


def get_bot_token():
    return (get_setting("tg_bot_token") or os.environ.get("TELEGRAM_BOT_TOKEN", "")).strip()


def get_bot_chat():
    return (get_setting("tg_chat_id") or os.environ.get("TELEGRAM_ADMIN_CHAT_ID", "")).strip()


def get_bot_secret():
    return (get_setting("tg_webhook_secret") or os.environ.get("TELEGRAM_WEBHOOK_SECRET", "")).strip()


def get_public_url():
    return (get_setting("public_base_url") or os.environ.get("PUBLIC_BASE_URL", "")).strip()


def get_channel_id():
    return get_setting("tg_channel_id", "").strip()


def get_support_username():
    return get_setting("support_username", TELEGRAM_CONTACT).strip().lstrip("@")


def get_fampay_key():
    return (get_setting("fampay_api_key") or DEFAULT_FAMPAY_API_KEY).strip()


def is_maintenance():
    return get_setting("maintenance_mode", "0") == "1"


def is_admin_user(tg_id):
    a = get_bot_chat()
    return bool(a) and str(tg_id) == a


def _public_base():
    saved = get_public_url().rstrip("/")
    if saved:
        return saved
    if has_request_context():
        try:
            return request.host_url.rstrip("/")
        except Exception:
            pass
    env_url = (
        os.environ.get("PUBLIC_BASE_URL")
        or os.environ.get("RAILWAY_PUBLIC_DOMAIN")
        or os.environ.get("RENDER_EXTERNAL_URL")
        or ""
    ).strip().rstrip("/")
    if env_url:
        if not env_url.startswith("http"):
            env_url = "https://" + env_url
        return env_url
    return "https://asgard-x5.up.railway.app"


def _tool_emoji_from_endpoint(endpoints_str):
    ends = (endpoints_str or "").strip().split(",")
    first = ends[0].strip() if ends else ""
    return TOOL_EMOJI.get(first, "📦")


def _parse_endpoint_list(endpoints_str):
    return [e.strip() for e in (endpoints_str or "").split(",") if e.strip()]


def find_product_for_tool(tool_id):
    """Exact endpoint match (fixes LIKE '%pan%' matching 'panadv' / 'pantogstin')."""
    products = db_fetch("SELECT * FROM api_products ORDER BY id")
    for p in products:
        ends = _parse_endpoint_list(p.get("endpoints"))
        if tool_id in ends:
            return p
    return None


def is_tool_under_maintenance(tool_id):
    """Returns (is_maint, product_name) using exact comma-token matching."""
    products = db_fetch("SELECT name, endpoints, maintenance, status FROM api_products WHERE maintenance = 1 OR status != 'active'")
    for p in products:
        ends = _parse_endpoint_list(p.get("endpoints"))
        if tool_id in ends or "all" in ends:
            if p.get("maintenance"):
                return True, p.get("name") or tool_id
    return False, None


def is_active_reseller(user):
    if not user:
        return False
    if user.get("reseller_status") != "approved":
        return False
    exp = parse_iso(user.get("reseller_expires_at"))
    if not exp:
        return False
    return now_utc() < exp


def refresh_user_reseller_status(user):
    if not user:
        return user
    if user.get("reseller_status") == "approved":
        exp = parse_iso(user.get("reseller_expires_at"))
        if exp and now_utc() >= exp:
            db_write(
                "UPDATE users SET reseller_status='none', reseller_expires_at=NULL WHERE tg_id=?",
                (user["tg_id"],),
            )
            user["reseller_status"] = "none"
            user["reseller_expires_at"] = None
    return user


def refresh_web_user_reseller_status(user):
    if not user:
        return user
    if user.get("reseller_status") == "approved":
        exp = parse_iso(user.get("reseller_expires_at"))
        if exp and now_utc() >= exp:
            db_write(
                "UPDATE web_users SET reseller_status='none', reseller_expires_at=NULL WHERE id=?",
                (user["id"],),
            )
            user["reseller_status"] = "none"
            user["reseller_expires_at"] = None
    return user


# ----------------------------- SEED & PRICES ---------------------
def apply_default_prices(force=False):
    products = db_fetch("SELECT * FROM api_products")
    updated = 0
    for p in products:
        eid = (p.get("endpoints") or "").strip().split(",")[0].strip()
        tier = TOOL_TIER.get(eid)
        if not tier:
            continue
        if not force and any(
            float(p.get(k) or 0) > 0
            for k in ("price_1d", "price_1w", "price_1m", "price_3m", "price_lt")
        ):
            continue
        p1d, p1w, p1m, p3m, plt = DEFAULT_PLAN_PRICES[tier]
        db_write(
            "UPDATE api_products SET price_1d=?, price_1w=?, price_1m=?, price_3m=?, price_lt=? WHERE id=?",
            (p1d, p1w, p1m, p3m, plt, p["id"]),
        )
        updated += 1
    return updated


def seed_products():
    for t in TOOLS:
        existing = db_one("SELECT id FROM api_products WHERE endpoints = ?", (t["id"],))
        if not existing:
            params_txt = ", ".join(t["params"])
            tier = TOOL_TIER.get(t["id"], "basic")
            p1d, p1w, p1m, p3m, plt = DEFAULT_PLAN_PRICES[tier]
            emo = t.get("emoji", "📦")
            db_write(
                "INSERT INTO api_products(name,description,endpoints,price_1d,price_1w,price_1m,price_3m,price_lt,status,maintenance,created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (
                    f"{t['label']}",
                    f"{emo} Params: {params_txt}",
                    t["id"],
                    p1d, p1w, p1m, p3m, plt,
                    "active", 0, iso(now_utc()),
                ),
            )
    apply_default_prices(force=False)


def init_db():
    c = _conn()
    try:
        c.execute("PRAGMA journal_mode=WAL")
        c.executescript(
            """
        CREATE TABLE IF NOT EXISTS api_keys(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            key TEXT UNIQUE NOT NULL, name TEXT DEFAULT '', by_name TEXT DEFAULT '',
            tools TEXT DEFAULT 'all', created_at TEXT NOT NULL, expires_at TEXT,
            req_limit INTEGER DEFAULT 0, req_count INTEGER DEFAULT 0,
            status TEXT DEFAULT 'active', price REAL DEFAULT 0,
            note TEXT DEFAULT '', last_used TEXT
        );
        CREATE TABLE IF NOT EXISTS logs(
            id INTEGER PRIMARY KEY AUTOINCREMENT, key TEXT, name TEXT, tool TEXT,
            query TEXT, ip TEXT, status TEXT, ts TEXT
        );
        CREATE TABLE IF NOT EXISTS members(
            id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL, name TEXT DEFAULT '', created_at TEXT NOT NULL,
            status TEXT DEFAULT 'active', created_by TEXT DEFAULT 'telegram',
            last_login TEXT, expires_at TEXT
        );
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT, tg_id INTEGER UNIQUE NOT NULL,
            username TEXT DEFAULT '', first_name TEXT DEFAULT '',
            wallet REAL DEFAULT 0, reseller_status TEXT DEFAULT 'none',
            reseller_expires_at TEXT,
            created_at TEXT NOT NULL, last_active TEXT
        );
        CREATE TABLE IF NOT EXISTS web_users(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT DEFAULT '',
            password_hash TEXT NOT NULL,
            wallet REAL DEFAULT 0,
            reseller_status TEXT DEFAULT 'none',
            reseller_expires_at TEXT,
            tg_id INTEGER,
            created_at TEXT NOT NULL,
            last_active TEXT
        );
        CREATE TABLE IF NOT EXISTS wallet_txns(
            id INTEGER PRIMARY KEY AUTOINCREMENT, tg_id INTEGER NOT NULL,
            amount REAL NOT NULL, type TEXT NOT NULL, status TEXT DEFAULT 'pending',
            razorpay_qr_id TEXT DEFAULT '', razorpay_payment_id TEXT DEFAULT '',
            fampay_order_id TEXT DEFAULT '',
            description TEXT DEFAULT '', created_at TEXT NOT NULL,
            source TEXT DEFAULT 'telegram',
            web_user_id INTEGER
        );
        CREATE TABLE IF NOT EXISTS api_products(
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
            description TEXT DEFAULT '', endpoints TEXT DEFAULT '',
            price_1d REAL DEFAULT 0, price_1w REAL DEFAULT 0,
            price_1m REAL DEFAULT 0, price_3m REAL DEFAULT 0,
            price_lt REAL DEFAULT 0, status TEXT DEFAULT 'active',
            maintenance INTEGER DEFAULT 0, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS orders(
            id INTEGER PRIMARY KEY AUTOINCREMENT, tg_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL, product_name TEXT DEFAULT '',
            plan TEXT NOT NULL, amount REAL NOT NULL, api_key TEXT NOT NULL,
            expires_at TEXT, status TEXT DEFAULT 'active', created_at TEXT NOT NULL,
            source TEXT DEFAULT 'telegram',
            web_user_id INTEGER
        );
        CREATE TABLE IF NOT EXISTS tutorials(
            id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,
            file_id TEXT NOT NULL, file_type TEXT DEFAULT 'video', created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_logs_key ON logs(key);
        CREATE INDEX IF NOT EXISTS idx_logs_ts  ON logs(ts);
        CREATE INDEX IF NOT EXISTS idx_users_tg ON users(tg_id);
        CREATE INDEX IF NOT EXISTS idx_orders_tg ON orders(tg_id);
        CREATE INDEX IF NOT EXISTS idx_web_users_name ON web_users(username);
        """
        )
        # Safe migrations for existing v13 databases
        migrations = [
            "ALTER TABLE api_products ADD COLUMN maintenance INTEGER DEFAULT 0",
            "ALTER TABLE users ADD COLUMN reseller_expires_at TEXT",
            "ALTER TABLE wallet_txns ADD COLUMN fampay_order_id TEXT DEFAULT ''",
            "ALTER TABLE wallet_txns ADD COLUMN source TEXT DEFAULT 'telegram'",
            "ALTER TABLE wallet_txns ADD COLUMN web_user_id INTEGER",
            "ALTER TABLE orders ADD COLUMN source TEXT DEFAULT 'telegram'",
            "ALTER TABLE orders ADD COLUMN web_user_id INTEGER",
        ]
        for sql in migrations:
            try:
                c.execute(sql)
            except sqlite3.OperationalError:
                pass
        c.commit()
    finally:
        c.close()
    try:
        seed_products()
    except Exception as e:
        print(f"[seed] {e}")


init_db()

# ----------------------------- AUTH DECORATORS -------------------
def admin_required(f):
    @wraps(f)
    def wrapper(*a, **kw):
        if not session.get("admin"):
            if request.path.startswith("/admin/api/"):
                return jsonify(ok=False, error="Unauthorized"), 401
            return redirect("/admin/login")
        return f(*a, **kw)
    return wrapper


def super_admin_required(f):
    @wraps(f)
    def wrapper(*a, **kw):
        if not session.get("admin"):
            return jsonify(ok=False, error="Unauthorized"), 401
        if session.get("role") != "admin":
            return jsonify(ok=False, error="Admin only"), 403
        return f(*a, **kw)
    return wrapper


def current_web_user():
    uid = session.get("web_uid")
    if not uid:
        return None
    u = db_one("SELECT * FROM web_users WHERE id = ?", (uid,))
    if not u:
        session.pop("web_uid", None)
        return None
    return refresh_web_user_reseller_status(u)


def web_user_public(u):
    if not u:
        return None
    return {
        "id": u["id"],
        "username": u["username"],
        "email": u.get("email") or "",
        "wallet": round(float(u.get("wallet") or 0), 2),
        "reseller_status": u.get("reseller_status") or "none",
        "reseller_active": is_active_reseller(u),
        "reseller_expires_at": u.get("reseller_expires_at"),
        "created_at": u.get("created_at"),
    }


def web_login_required(f):
    @wraps(f)
    def wrapper(*a, **kw):
        u = current_web_user()
        if not u:
            return jsonify(ok=False, error="Please sign in first"), 401
        return f(u, *a, **kw)
    return wrapper


# ----------------------------- KEY HELPERS -----------------------
def key_state(row):
    if not row:
        return row
    exp = parse_iso(row.get("expires_at"))
    now = now_utc()
    row["expired"] = bool(exp and now >= exp)
    row["expires_ms"] = int(exp.timestamp() * 1000) if exp else None
    row["expires_human"] = humanize_expiry(exp)
    row["seconds_left"] = int((exp - now).total_seconds()) if exp else None
    lim = int(row.get("req_limit") or 0)
    used = int(row.get("req_count") or 0)
    row["remaining"] = max(0, lim - used) if lim > 0 else None
    return row


def _err_response(kind, title, message, advice, status_code):
    return (
        jsonify(
            ok=False, error=kind, title=title, message=message, advice=advice,
            contact=f"@{TELEGRAM_CONTACT}", contact_url=TELEGRAM_URL,
            buy_url=_public_base(), brand=BRAND,
        ),
        status_code,
    )


def check_key(key, tool_id):
    row = db_one("SELECT * FROM api_keys WHERE key = ?", (key,))
    if not row:
        return None, _err_response(
            "invalid", "❌ Invalid API Key",
            "The API key you provided does not exist.",
            f"Buy a key at {_public_base()} or @{TELEGRAM_CONTACT}", 401,
        )
    if row["status"] != "active":
        return None, _err_response(
            "suspended", "🚫 Key Suspended",
            "This key has been suspended.",
            f"Resume in My Keys or contact @{TELEGRAM_CONTACT}", 403,
        )
    exp = parse_iso(row["expires_at"])
    if exp and now_utc() >= exp:
        return None, _err_response(
            "expired", "⛔ Key Expired",
            f"Expired on {exp.strftime('%d %b %Y %H:%M UTC')}.",
            f"Buy a fresh key at {_public_base()} · @{TELEGRAM_CONTACT}", 403,
        )
    allowed = [x.strip() for x in (row["tools"] or "all").split(",") if x.strip()]
    if "all" not in allowed and tool_id not in allowed:
        return None, _err_response(
            "forbidden", "🔒 Tool Not Allowed",
            f"Your key is not authorised for '{tool_id}'.",
            f"Upgrade plan · @{TELEGRAM_CONTACT}", 403,
        )
    lim = int(row["req_limit"] or 0)
    if lim > 0 and int(row["req_count"] or 0) >= lim:
        return None, _err_response(
            "limit", "📊 Request Limit Reached",
            f"Used {row['req_count']}/{lim} requests.",
            f"Buy more · @{TELEGRAM_CONTACT}", 429,
        )
    return row, None


def log_request(key, name, tool, query, status):
    db_write(
        "INSERT INTO logs(key,name,tool,query,ip,status,ts) VALUES (?,?,?,?,?,?,?)",
        (
            key, name, tool, str(query)[:400],
            request.headers.get("X-Forwarded-For", request.remote_addr or ""),
            status, iso(now_utc()),
        ),
    )


# ============================================================
#              FAMPAY GATEWAY · API helpers
# ============================================================
def fampay_create_order(amount_inr, user_ref, customer_name=""):
    api_key = get_fampay_key()
    if not api_key:
        return {"error": "FamPay API key not configured"}
    try:
        payload = {
            "api_key": api_key,
            "amount": float(round(amount_inr, 2)),
            "customer_name": customer_name or f"User {user_ref}",
        }
        r = requests.post(f"{FAMPAY_BASE}/api/create-order", json=payload, timeout=25)
        data = r.json()
        if r.status_code != 200 or data.get("status") != "success":
            return {"error": data.get("message") or data.get("error") or f"HTTP {r.status_code}"}
        return data.get("data", {})
    except Exception as e:
        return {"error": f"Network error: {e}"}


def fampay_check_order(order_id):
    api_key = get_fampay_key()
    if not api_key:
        return {"error": "FamPay API key not configured"}
    try:
        r = requests.get(
            f"{FAMPAY_BASE}/api/verify-order.php",
            params={"api_key": api_key, "order_id": order_id},
            timeout=15,
        )
        return r.json()
    except Exception as e:
        return {"error": str(e)}


def settle_fampay_order(order_id):
    """
    Atomically checks FamPay and credits wallet ONCE (prevents double-credit race).
    Returns dict: {state: 'pending'|'success'|'expired'|'failed'|'error', ...}
    """
    txn = db_one("SELECT * FROM wallet_txns WHERE fampay_order_id = ?", (order_id,))
    if not txn:
        return {"state": "error", "error": "Transaction not found"}
    if txn["status"] == "success":
        return {"state": "success", "amount": float(txn["amount"]), "already_credited": True}
    if txn["status"] == "failed":
        return {"state": "failed", "error": "Payment expired or failed"}

    res = fampay_check_order(order_id)
    if "error" in res:
        return {"state": "pending", "note": res["error"]}

    status = str(res.get("status", "")).lower()
    if status == "success":
        data = res.get("data", {})
        paid_amt = float(data.get("amount", txn["amount"]) or txn["amount"])
        utr = str(data.get("utr", ""))
        tx_ref = str(data.get("transaction_id", ""))

        # Atomic claim so two pollers can never double-credit
        c = _conn()
        try:
            cur = c.execute(
                "UPDATE wallet_txns SET status='success', razorpay_payment_id=? "
                "WHERE fampay_order_id=? AND status='pending'",
                (tx_ref, order_id),
            )
            if cur.rowcount != 1:
                c.commit()
                return {"state": "success", "amount": paid_amt, "already_credited": True, "utr": utr}

            if txn.get("source") == "web" and txn.get("web_user_id"):
                c.execute(
                    "UPDATE web_users SET wallet = ROUND(wallet + ?, 2) WHERE id = ?",
                    (paid_amt, txn["web_user_id"]),
                )
                row = c.execute("SELECT wallet FROM web_users WHERE id = ?", (txn["web_user_id"],)).fetchone()
                new_bal = float(row[0]) if row else paid_amt
            else:
                c.execute(
                    "UPDATE users SET wallet = ROUND(wallet + ?, 2) WHERE tg_id = ?",
                    (paid_amt, txn["tg_id"]),
                )
                row = c.execute("SELECT wallet FROM users WHERE tg_id = ?", (txn["tg_id"],)).fetchone()
                new_bal = float(row[0]) if row else paid_amt
            c.commit()
        finally:
            c.close()

        return {"state": "success", "amount": paid_amt, "new_balance": new_bal, "utr": utr}

    if status in ("expired", "failed", "cancelled"):
        db_write(
            "UPDATE wallet_txns SET status='failed' WHERE fampay_order_id=? AND status='pending'",
            (order_id,),
        )
        return {"state": "expired"}

    return {"state": "pending"}


# ============================================================
#              CATALOG BUILDER (shared by /, /api, /web/api)
# ============================================================
def build_catalog(include_reseller_price=False):
    base = _public_base()
    global_maint = is_maintenance()
    products = db_fetch("SELECT * FROM api_products ORDER BY id")
    items = []
    online_count = 0
    maint_count = 0
    disabled_count = 0

    for p in products:
        ends = _parse_endpoint_list(p.get("endpoints"))
        first_id = ends[0] if ends else "all"
        tool = TOOL_MAP.get(first_id)
        tier = TOOL_TIER.get(first_id, "basic")
        meta = TIER_META.get(tier, {"label": "Other", "icon": "📦", "order": 99})
        params = tool["params"] if tool else []
        param_qs = "&".join(f"{pr}=YOUR_{pr.upper()}" for pr in params)
        sample_url = (
            f"{base}/api/{first_id}?key=YOUR_API_KEY" + (f"&{param_qs}" if param_qs else "")
            if first_id != "all"
            else f"{base}/api/<endpoint>?key=YOUR_API_KEY"
        )
        is_active = (p.get("status") == "active")
        is_maint = bool(p.get("maintenance")) or global_maint
        if not is_active:
            state = "disabled"
            disabled_count += 1
        elif is_maint:
            state = "maintenance"
            maint_count += 1
        else:
            state = "operational"
            online_count += 1

        prices = {
            "1d": float(p.get("price_1d") or 0),
            "1w": float(p.get("price_1w") or 0),
            "1m": float(p.get("price_1m") or 0),
            "3m": float(p.get("price_3m") or 0),
            "lt": float(p.get("price_lt") or 0),
        }
        nz = [v for v in prices.values() if v > 0]
        min_price = min(nz) if nz else 0.0

        item = {
            "id": p["id"],
            "name": p["name"],
            "description": p.get("description") or "",
            "emoji": _tool_emoji_from_endpoint(p.get("endpoints")),
            "endpoint_id": first_id,
            "endpoints": ends,
            "category_key": tier,
            "category": meta["label"],
            "category_icon": meta["icon"],
            "category_order": meta["order"],
            "params": params,
            "sample_url": sample_url,
            "prices": prices,
            "min_price": min_price,
            "status": p.get("status") or "active",
            "maintenance": bool(p.get("maintenance")),
            "global_maintenance": global_maint,
            "state": state,
            "available": state == "operational",
            "req_limit": 5000,
        }
        if include_reseller_price:
            item["reseller_prices"] = {k: round(v * 0.5, 2) for k, v in prices.items()}
        items.append(item)

    return {
        "brand": BRAND,
        "base_url": base,
        "api_base": f"{base}/api",
        "admin_url": f"{base}/api/admin",
        "telegram_url": TELEGRAM_URL,
        "support_username": get_support_username(),
        "reseller_price": float(get_setting("reseller_price", "149") or 149),
        "global_maintenance": global_maint,
        "summary": {
            "total": len(items),
            "operational": online_count,
            "maintenance": maint_count,
            "disabled": disabled_count,
        },
        "items": items,
    }


# ============================================================
#              TELEGRAM BOT CORE (FIXED POLLER + LOCK + ERRORS)
# ============================================================
TG_STATE = {}
TG_OFFSET = 0
TG_POLL_RUNNING = False
TG_LOCK = threading.Lock()
TG_FILE_LOCK_HANDLE = None
TG_BOT_INFO = {
    "username": "",
    "started_at": None,
    "last_update_at": None,
    "last_error": "",
    "poll_cycles": 0,
    "mode": "stopped",
}


def _tg_api(method, **params):
    token = get_bot_token()
    if not token:
        return None
    try:
        r = requests.post(
            f"https://api.telegram.org/bot{token}/{method}",
            json=params,
            timeout=25,
        )
        data = r.json()
        if not data.get("ok"):
            desc = data.get("description", "unknown error")
            # Ignore harmless "message is not modified" edits
            if "message is not modified" not in desc.lower():
                TG_BOT_INFO["last_error"] = f"{method}: {desc}"
                print(f"[bot] API {method} failed: {desc}")
        return data
    except Exception as e:
        TG_BOT_INFO["last_error"] = f"{method}: {e}"
        print(f"[bot] API {method} exception: {e}")
        return None


def _tg_send(chat_id, text, reply_markup=None, parse_mode="HTML"):
    params = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": parse_mode,
        "disable_web_page_preview": True,
    }
    if reply_markup:
        params["reply_markup"] = reply_markup
    return _tg_api("sendMessage", **params)


def _tg_photo(chat_id, photo, caption=None, reply_markup=None):
    params = {"chat_id": chat_id, "photo": photo}
    if caption:
        params["caption"] = caption[:1020]
        params["parse_mode"] = "HTML"
    if reply_markup:
        params["reply_markup"] = reply_markup
    return _tg_api("sendPhoto", **params)


def _tg_edit(chat_id, message_id, text, reply_markup=None, is_photo=False):
    # FIX: Telegram cannot editMessageText on a photo message; replace cleanly instead.
    if is_photo:
        try:
            _tg_delete(chat_id, message_id)
        except Exception:
            pass
        return _tg_send(chat_id, text, reply_markup=reply_markup)

    params = {
        "chat_id": chat_id,
        "message_id": message_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    if reply_markup:
        params["reply_markup"] = reply_markup
    res = _tg_api("editMessageText", **params)
    if res and not res.get("ok"):
        desc = (res.get("description") or "").lower()
        if "there is no text in the message" in desc or "message can't be edited" in desc:
            try:
                _tg_delete(chat_id, message_id)
            except Exception:
                pass
            return _tg_send(chat_id, text, reply_markup=reply_markup)
    return res


def _tg_delete(chat_id, message_id):
    return _tg_api("deleteMessage", chat_id=chat_id, message_id=message_id)


def _tg_answer_cb(cb_id, text="", show_alert=False):
    if not cb_id:
        return None
    return _tg_api(
        "answerCallbackQuery",
        callback_query_id=str(cb_id),
        text=text,
        show_alert=show_alert,
    )


def _tg_video(chat_id, file_id, caption=None):
    params = {"chat_id": chat_id, "video": file_id}
    if caption:
        params["caption"] = caption[:1020]
        params["parse_mode"] = "HTML"
    return _tg_api("sendVideo", **params)


def _gen_password(n=12):
    alphabet = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKMNPQRSTUVWXYZ23456789"
    return "".join(secrets.choice(alphabet) for _ in range(n))


def _fmt_duration(td):
    if not td:
        return "never"
    total = int(td.total_seconds())
    days = total // 86400
    hours = (total % 86400) // 3600
    mins = (total % 3600) // 60
    parts = []
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    if mins and not days:
        parts.append(f"{mins}m")
    return " ".join(parts) or f"{total}s"


def _create_member(username, password, duration_str):
    username = (username or "").strip()
    if len(username) < 3 or len(username) > 30 or not all(c.isalnum() or c in "-_." for c in username):
        return False, "❌ Invalid username. Use 3-30 chars."
    if db_one("SELECT id FROM members WHERE username = ?", (username,)):
        return False, f"❌ Username <code>{username}</code> already exists."
    td = parse_duration(duration_str)
    if not td:
        return False, "❌ Invalid duration. Use e.g. <code>1s</code>, <code>30m</code>, <code>2h</code>, <code>7d</code>, <code>1y</code>."
    expires_at = iso(now_utc() + td)
    if not password:
        password = _gen_password(12)
    db_write(
        "INSERT INTO members(username,password_hash,name,created_at,status,created_by,expires_at) VALUES(?,?,?,?,?,?,?)",
        (username, generate_password_hash(password), username, iso(now_utc()), "active", "telegram", expires_at),
    )
    base = _public_base()
    text = (
        "✅ <b>Member Created!</b>\n\n"
        f"👤 <b>Username:</b>\n<code>{username}</code>\n\n"
        f"🔑 <b>Password:</b>\n<code>{password}</code>\n\n"
        f"⏱ <b>Duration:</b> {_fmt_duration(td)}\n"
        f"📅 <b>Expires:</b> {parse_iso(expires_at).strftime('%d %b %Y · %H:%M UTC')}\n\n"
        f"🌐 <b>Login URL:</b>\n<code>{base}/api/admin</code>"
    )
    return True, text


# ---------------------- User management --------------------------
def ensure_user(tg_id, username="", first_name=""):
    row = db_one("SELECT * FROM users WHERE tg_id = ?", (tg_id,))
    if not row:
        db_write(
            "INSERT INTO users(tg_id,username,first_name,wallet,reseller_status,created_at) VALUES (?,?,?,0,'none',?)",
            (tg_id, username or "", first_name or "", iso(now_utc())),
        )
        row = db_one("SELECT * FROM users WHERE tg_id = ?", (tg_id,))
    else:
        db_write(
            "UPDATE users SET username=?, first_name=?, last_active=? WHERE tg_id=?",
            (username or row["username"], first_name or row["first_name"], iso(now_utc()), tg_id),
        )
        row = refresh_user_reseller_status(row)
    return row


def notify_channel(user_label, user_ref, product_name, amount, wallet_balance, api_key, source="telegram"):
    ch = get_channel_id()
    if not ch:
        return
    src = "WEB STORE" if source == "web" else "TELEGRAM BOT"
    text = (
        f"🛒 <b>NEW API PURCHASE ({src})</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"👤 <b>User:</b> {user_label}\n"
        f"🆔 <b>ID:</b> <code>{user_ref}</code>\n"
        f"📦 <b>API:</b> {product_name}\n"
        f"💰 <b>Paid:</b> ₹{amount:.2f}\n"
        f"💳 <b>Wallet:</b> ₹{wallet_balance:.2f}\n"
        f"🔑 <b>Key:</b> <code>{api_key}</code>\n"
        f"⏰ {now_utc().strftime('%d %b %Y · %H:%M UTC')}"
    )
    try:
        _tg_send(ch, text)
    except Exception:
        pass


# ============================================================
#              FULL ENDPOINT URLS
# ============================================================
def format_endpoints(product):
    base = _public_base()
    ends = (product.get("endpoints") or "").strip()
    if not ends or ends == "all":
        return [f"{base}/api/<endpoint>?key=YOUR_API_KEY"]
    urls = []
    for eid in ends.split(","):
        eid = eid.strip()
        tool = TOOL_MAP.get(eid)
        if tool:
            params_parts = "&".join(f"{p}=YOUR_{p.upper()}" for p in tool["params"])
            urls.append(f"{base}/api/{eid}?key=YOUR_API_KEY&{params_parts}")
    return urls or [f"{base}/api/unknown?key=YOUR_API_KEY"]


def format_endpoints_html(product):
    urls = format_endpoints(product)
    return "\n".join(f"🔗 <code>{u}</code>" for u in urls)


# ============================================================
#              PROFESSIONAL FULL-WIDTH MENUS
# ============================================================
def main_menu_kb(tg_id=None):
    user = db_one("SELECT * FROM users WHERE tg_id=?", (tg_id,)) if tg_id else None
    is_res = is_active_reseller(user)
    kb = [
        [{"text": "🛍️ API SHOP", "callback_data": "shop"}],
        [{"text": "🌐 OPEN WEB STORE", "url": _public_base()}],
        [{"text": "👤 MY PROFILE", "callback_data": "profile"}, {"text": "📦 MY ORDERS", "callback_data": "orders"}],
        [{"text": "💰 MY WALLET", "callback_data": "wallet"}, {"text": "💳 ADD FUND", "callback_data": "addfund"}],
        [{"text": "📖 HOW TO PURCHASE", "callback_data": "howto"}, {"text": "🎬 PURCHASE TUTORIAL", "callback_data": "tutorial"}],
        [{"text": "🆘 HELP & SUPPORT", "callback_data": "support"}],
    ]
    if not is_res:
        kb.append([{"text": "💼 BECOME A RESELLER (50% OFF)", "callback_data": "reseller"}])
    if tg_id and is_admin_user(tg_id):
        kb.append([{"text": "🔐 ADMIN CONTROL PANEL", "callback_data": "adm_menu"}])
    return {"inline_keyboard": kb}


def back_kb(target="menu"):
    return {"inline_keyboard": [[{"text": "🔙 BACK TO MAIN MENU", "callback_data": target}]]}


def shop_kb(tg_id=None):
    user = db_one("SELECT * FROM users WHERE tg_id=?", (tg_id,)) if tg_id else None
    is_res = is_active_reseller(user)
    products = db_fetch("SELECT * FROM api_products WHERE status='active' ORDER BY id")
    kb = []
    if not products:
        kb.append([{"text": "⚠️ No APIs available", "callback_data": "menu"}])
    else:
        for p in products:
            emo = _tool_emoji_from_endpoint(p.get("endpoints"))
            maint = p.get("maintenance", 0)
            prices = [float(p.get(k) or 0) for k in ("price_1d", "price_1w", "price_1m", "price_3m", "price_lt")]
            nz = [x for x in prices if x > 0]
            if nz:
                min_p = min(nz) * (0.5 if is_res else 1.0)
                min_price = f" — ₹{min_p:.0f}+" if min_p > 0 else ""
            else:
                min_price = ""
            lock = " 🔧 MAINT" if maint else ""
            label = f"{emo} {p['name']}{lock}{min_price}"
            kb.append([{"text": label, "callback_data": f"product_{p['id']}"}])
    kb.append([{"text": "🔙 BACK TO MAIN MENU", "callback_data": "menu"}])
    return {"inline_keyboard": kb}


def product_kb(pid, tg_id=None):
    p = db_one("SELECT * FROM api_products WHERE id=?", (pid,))
    if not p:
        return back_kb("shop")
    user = db_one("SELECT * FROM users WHERE tg_id=?", (tg_id,)) if tg_id else None
    is_res = is_active_reseller(user)
    emo = _tool_emoji_from_endpoint(p.get("endpoints"))
    if p.get("maintenance"):
        return {
            "inline_keyboard": [
                [{"text": "🔧 API UNDER MAINTENANCE", "callback_data": "noop"}],
                [{"text": "🔙 BACK TO API SHOP", "callback_data": "shop"}],
                [{"text": "🏠 MAIN MENU", "callback_data": "menu"}],
            ]
        }
    kb = []
    plans = [
        ("1d", f"{emo} 🔑 1 DAY", "price_1d"),
        ("1w", f"{emo} 🔑 1 WEEK", "price_1w"),
        ("1m", f"{emo} 🔑 1 MONTH", "price_1m"),
        ("3m", f"{emo} 🔑 3 MONTHS", "price_3m"),
        ("lt", f"{emo} ♾ LIFETIME", "price_lt"),
    ]
    for key, label, col in plans:
        price = float(p.get(col) or 0)
        if price > 0:
            show_price = price * 0.5 if is_res else price
            kb.append([{"text": f"{label} — ₹{show_price:.0f}", "callback_data": f"buy_{pid}_{key}"}])
    if not kb:
        kb.append([{"text": "⚠️ PRICING NOT SET", "callback_data": "noop"}])
    if not is_res:
        price_rs = float(get_setting("reseller_price", "149") or 149)
        kb.append([{"text": f"⭐ UPGRADE TO RESELLER — ₹{price_rs:.0f}", "callback_data": "reseller"}])
    kb.append([{"text": "🔙 BACK TO API SHOP", "callback_data": "shop"}])
    kb.append([{"text": "🏠 MAIN MENU", "callback_data": "menu"}])
    return {"inline_keyboard": kb}


def admin_menu_kb():
    return {
        "inline_keyboard": [
            [{"text": "📊 STATISTICS", "callback_data": "adm_stats"}],
            [{"text": f"📦 ALL PRODUCTS ({TOTAL_TOOLS})", "callback_data": "adm_products"}],
            [{"text": "⚡ APPLY ALL DEFAULT PRICES (1 CLICK)", "callback_data": "adm_apply_prices"}],
            [{"text": "👥 USERS", "callback_data": "adm_users"}, {"text": "💼 RESELLERS", "callback_data": "adm_resellers"}],
            [{"text": "📢 BROADCAST", "callback_data": "adm_broadcast"}, {"text": "🎬 TUTORIALS", "callback_data": "adm_tutorials"}],
            [{"text": "⚙️ SETTINGS", "callback_data": "adm_settings"}, {"text": "🔧 GLOBAL MAINTENANCE", "callback_data": "adm_maint"}],
            [{"text": "❌ CLOSE PANEL", "callback_data": "adm_close"}],
        ]
    }


WELCOME_TEXT = (
    "🏛️ <b>SHAYAN_EXPLORER · API MARKETPLACE</b>\n"
    "━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
    "⚡ <b>Premium OSINT API Store</b>\n"
    f"📡 <b>{TOTAL_TOOLS} APIs Available</b>\n"
    "🔑 <b>Instant Key Delivery</b>\n"
    "💳 <b>UPI / QR Instant Wallet Top-up</b>\n"
    "💼 <b>Reseller Program — 50% OFF</b>\n\n"
    "━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
    "👇 <b>Select an option from the menu below:</b>"
)

HOWTO_TEXT = (
    "📖 <b>HOW TO PURCHASE AN API</b>\n"
    "━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
    "1️⃣ Open <b>💳 ADD FUND</b> and enter amount.\n"
    "2️⃣ Scan the UPI QR code or tap Pay Link.\n"
    "3️⃣ Wallet is credited automatically ✅\n"
    "4️⃣ Open <b>🛍️ API SHOP</b> and choose your API.\n"
    "5️⃣ Choose plan (1D / 1W / 1M / 3M / Lifetime).\n"
    "6️⃣ Enter your <b>Key Name / Owner (by)</b>.\n"
    "7️⃣ Receive your key + full endpoints instantly!\n\n"
    "✨ Every API includes <b>5000 requests</b>."
)


# ============================================================
#              TELEGRAM USER VIEWS
# ============================================================
def show_profile(chat_id, message_id, tg_id, is_photo=False):
    u = ensure_user(tg_id)
    if not u:
        return
    is_res = is_active_reseller(u)
    active = db_one("SELECT COUNT(*) c FROM orders WHERE tg_id=? AND status='active'", (tg_id,))["c"]
    total_orders = db_one("SELECT COUNT(*) c FROM orders WHERE tg_id=?", (tg_id,))["c"]
    if is_res:
        rexp = parse_iso(u.get("reseller_expires_at"))
        reseller_badge = f"✅ ACTIVE (50% OFF) · exp {rexp.strftime('%d %b %Y') if rexp else '30d'}"
    else:
        reseller_badge = "➖ NONE"
    text = (
        f"👤 <b>MY PROFILE</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"🆔 <b>Telegram ID:</b> <code>{u['tg_id']}</code>\n"
        f"📛 <b>Username:</b> @{u['username'] or 'N/A'}\n"
        f"👋 <b>Name:</b> {u['first_name'] or 'N/A'}\n"
        f"💼 <b>Reseller Status:</b> {reseller_badge}\n"
        f"💰 <b>Wallet Balance:</b> ₹{u['wallet']:.2f}\n"
        f"🟢 <b>Active Orders:</b> {active}\n"
        f"📦 <b>Total Orders:</b> {total_orders}\n"
        f"📅 <b>Joined:</b> {u['created_at'][:10]}"
    )
    _tg_edit(chat_id, message_id, text, back_kb("menu"), is_photo=is_photo)


def show_orders(chat_id, message_id, tg_id, is_photo=False):
    orders = db_fetch("SELECT * FROM orders WHERE tg_id=? AND source!='web' ORDER BY id DESC LIMIT 10", (tg_id,))
    if not orders:
        _tg_edit(
            chat_id, message_id,
            "📦 <b>MY ORDERS</b>\n━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n🛒 You haven't purchased any API yet.",
            {"inline_keyboard": [[{"text": "🛍️ API SHOP", "callback_data": "shop"}], [{"text": "🏠 MAIN MENU", "callback_data": "menu"}]]},
            is_photo=is_photo,
        )
        return
    lines = ["📦 <b>MY ORDERS</b>", "━━━━━━━━━━━━━━━━━━━━━━━━━━"]
    kb = []
    for o in orders:
        exp = parse_iso(o["expires_at"])
        exp_s = exp.strftime("%d %b %Y") if exp else "♾ Lifetime"
        is_exp = bool(exp and now_utc() >= exp)
        status = "🔴 EXPIRED" if is_exp else ("⏸ STOPPED" if o["status"] == "stopped" else "🟢 ACTIVE")
        lines.append(
            f"\n<b>Order #{o['id']} · {o['product_name']}</b>\n"
            f"   📅 {o['plan'].upper()} · ₹{o['amount']:.2f}\n"
            f"   {status} · Exp: {exp_s}\n"
            f"   🔑 <code>{o['api_key']}</code>"
        )
        row = [{"text": f"📋 COPY KEY #{o['id']}", "copy_text": {"text": o["api_key"]}}]
        if not is_exp:
            if o["status"] == "active":
                row.append({"text": "⏸ STOP API", "callback_data": f"order_stop_{o['id']}"})
            else:
                row.append({"text": "▶️ START API", "callback_data": f"order_start_{o['id']}"})
        kb.append(row)
    kb.append([{"text": "🏠 MAIN MENU", "callback_data": "menu"}])
    _tg_edit(chat_id, message_id, "\n".join(lines), {"inline_keyboard": kb}, is_photo=is_photo)


def show_wallet(chat_id, message_id, tg_id, is_photo=False):
    u = ensure_user(tg_id)
    total_dep = db_one(
        "SELECT COALESCE(SUM(amount),0) s FROM wallet_txns WHERE tg_id=? AND type='add' AND status='success'",
        (tg_id,),
    )["s"]
    total_spend = db_one(
        "SELECT COALESCE(SUM(amount),0) s FROM wallet_txns WHERE tg_id=? AND type='deduct' AND status='success'",
        (tg_id,),
    )["s"]
    success_cnt = db_one("SELECT COUNT(*) c FROM wallet_txns WHERE tg_id=? AND status='success'", (tg_id,))["c"]
    pending_cnt = db_one("SELECT COUNT(*) c FROM wallet_txns WHERE tg_id=? AND status='pending'", (tg_id,))["c"]
    failed_cnt = db_one("SELECT COUNT(*) c FROM wallet_txns WHERE tg_id=? AND status='failed'", (tg_id,))["c"]
    text = (
        f"💰 <b>MY WALLET</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"💳 <b>Current Balance:</b> ₹{u['wallet']:.2f}\n"
        f"📥 <b>Total Deposited:</b> ₹{total_dep:.2f}\n"
        f"📤 <b>Total Spent:</b> ₹{total_spend:.2f}\n\n"
        f"📊 <b>Transaction Summary:</b>\n"
        f"   ✅ Successful: {success_cnt}\n"
        f"   ⏳ Pending: {pending_cnt}\n"
        f"   ❌ Failed: {failed_cnt}"
    )
    _tg_edit(
        chat_id, message_id, text,
        {
            "inline_keyboard": [
                [{"text": "💳 ADD FUND", "callback_data": "addfund"}],
                [{"text": "📜 WALLET HISTORY", "callback_data": "wallet_history"}],
                [{"text": "🏠 MAIN MENU", "callback_data": "menu"}],
            ]
        },
        is_photo=is_photo,
    )


def show_wallet_history(chat_id, message_id, tg_id):
    txns = db_fetch("SELECT * FROM wallet_txns WHERE tg_id=? AND source!='web' ORDER BY id DESC LIMIT 20", (tg_id,))
    if not txns:
        _tg_edit(chat_id, message_id, "📜 <b>WALLET HISTORY</b>\n\n📭 No transactions yet.", back_kb("wallet"))
        return
    lines = ["📜 <b>WALLET HISTORY</b>", "━━━━━━━━━━━━━━━━━━━━━━━━━━"]
    for t in txns:
        emoji = "📥" if t["type"] == "add" else "📤"
        st = {"success": "✅", "pending": "⏳", "failed": "❌"}.get(t["status"], "❓")
        amt_s = f"+₹{t['amount']:.2f}" if t["type"] == "add" else f"-₹{t['amount']:.2f}"
        lines.append(f"\n{emoji} {st} <b>{amt_s}</b> · {t['description']}\n   ⏰ {t['created_at'][:16].replace('T',' ')}")
    _tg_edit(chat_id, message_id, "\n".join(lines)[:4000], back_kb("wallet"))


def show_support(chat_id, message_id, is_photo=False):
    sup = get_support_username()
    text = (
        f"🆘 <b>HELP &amp; SUPPORT</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"💬 Our support team is available 24/7.\n\n"
        f"📞 <b>Support Username:</b> @{sup}\n"
        f"🌐 <b>Web Store:</b> {_public_base()}\n\n"
        f"👇 <b>Tap below to start a chat:</b>"
    )
    _tg_edit(
        chat_id, message_id, text,
        {
            "inline_keyboard": [
                [{"text": "💬 CONTACT SUPPORT", "url": f"https://t.me/{sup}"}],
                [{"text": "🏠 MAIN MENU", "callback_data": "menu"}],
            ]
        },
        is_photo=is_photo,
    )


def show_tutorial(chat_id, message_id):
    rows = db_fetch("SELECT * FROM tutorials ORDER BY id DESC LIMIT 5")
    if not rows:
        _tg_edit(chat_id, message_id, "🎬 <b>PURCHASE TUTORIALS</b>\n\n📭 No tutorial uploaded yet.", back_kb("menu"))
        return
    _tg_edit(
        chat_id, message_id,
        "🎬 <b>PURCHASE TUTORIALS</b>\n━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n📺 Watch below:",
        back_kb("menu"),
    )
    for r in rows[:3]:
        try:
            _tg_video(chat_id, r["file_id"], caption=f"🎬 <b>{r['title']}</b>")
        except Exception:
            pass


def show_reseller(chat_id, message_id, tg_id):
    u = ensure_user(tg_id)
    if not u:
        return
    if is_active_reseller(u):
        rexp = parse_iso(u.get("reseller_expires_at"))
        exp_s = rexp.strftime("%d %b %Y · %H:%M UTC") if rexp else "30 Days"
        text = (
            "💼 <b>RESELLER PROGRAM</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
            "✅ <b>Status: ACTIVE RESELLER (50% OFF)</b>\n\n"
            f"📅 <b>Expires:</b> {exp_s}\n"
            "🎉 You already get <b>50% OFF</b> on every API purchase!\n"
            "✨ Discount is shown automatically in API Shop."
        )
        kb = {
            "inline_keyboard": [
                [{"text": "🛍️ API SHOP", "callback_data": "shop"}],
                [{"text": "🏠 MAIN MENU", "callback_data": "menu"}],
            ]
        }
    else:
        price = float(get_setting("reseller_price", "149") or 149)
        text = (
            f"💼 <b>BECOME A RESELLER (1 MONTH)</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
            f"💰 <b>Monthly Fee:</b> ₹{price:.0f}\n"
            f"⏱ <b>Validity:</b> 30 Days (Automatic Activation)\n\n"
            f"✨ <b>Benefits:</b>\n"
            f"   🎁 50% OFF on every API (half price shown in shop)\n"
            f"   ⚡ Instant activation — no waiting\n"
            f"   📈 Resell to your customers\n"
            f"   🆘 Priority support\n\n"
            f"💡 Fee is deducted from your wallet balance."
        )
        kb = {
            "inline_keyboard": [
                [{"text": f"⭐ UPGRADE TO RESELLER — ₹{price:.0f}", "callback_data": "reseller_apply"}],
                [{"text": "🏠 MAIN MENU", "callback_data": "menu"}],
            ]
        }
    _tg_edit(chat_id, message_id, text, kb)


def handle_reseller_apply(chat_id, message_id, cb_id, tg_id):
    # FIX: Use cb_id (not message_id) for answerCallbackQuery!
    u = ensure_user(tg_id)
    if not u:
        _tg_answer_cb(cb_id, "User error", True)
        return
    if is_active_reseller(u):
        _tg_answer_cb(cb_id, "Already an active reseller!", True)
        return
    price = float(get_setting("reseller_price", "149") or 149)
    if u["wallet"] < price:
        _tg_answer_cb(cb_id, "Insufficient balance", True)
        _tg_edit(
            chat_id, message_id,
            f"❌ <b>Insufficient Balance</b>\n\n💰 Wallet: ₹{u['wallet']:.2f}\n💳 Required: ₹{price:.0f}",
            {
                "inline_keyboard": [
                    [{"text": "💳 ADD FUND", "callback_data": "addfund"}],
                    [{"text": "🔙 BACK", "callback_data": "reseller"}],
                ]
            },
        )
        return

    c = _conn()
    try:
        expires_at = iso(now_utc() + timedelta(days=30))
        cur = c.execute(
            "UPDATE users SET wallet=ROUND(wallet-?,2), reseller_status='approved', reseller_expires_at=? "
            "WHERE tg_id=? AND wallet>=?",
            (price, expires_at, tg_id, price),
        )
        if cur.rowcount != 1:
            c.rollback()
            _tg_answer_cb(cb_id, "Insufficient balance", True)
            return
        c.execute(
            "INSERT INTO wallet_txns(tg_id,amount,type,status,description,created_at,source) VALUES (?,?,?,?,?,?,?)",
            (tg_id, price, "deduct", "success", "Reseller monthly fee (30 days)", iso(now_utc()), "telegram"),
        )
        row = c.execute("SELECT wallet FROM users WHERE tg_id=?", (tg_id,)).fetchone()
        new_bal = float(row[0]) if row else 0.0
        c.commit()
    finally:
        c.close()

    _tg_answer_cb(cb_id, "Reseller activated!")
    exp_s = parse_iso(expires_at).strftime("%d %b %Y · %H:%M UTC")
    admin_chat = get_bot_chat()
    if admin_chat:
        _tg_send(
            admin_chat,
            f"💼 <b>NEW RESELLER PURCHASED (AUTO-APPROVED)</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━━━\n\n"
            f"👤 <b>User:</b> @{u['username'] or 'N/A'}\n"
            f"🆔 <b>TG ID:</b> <code>{tg_id}</code>\n"
            f"💰 <b>Paid:</b> ₹{price:.0f}\n"
            f"📅 <b>Valid Till:</b> {exp_s}\n\n"
            f"👉 Admin Panel → Resellers to manage/remove.",
        )

    _tg_edit(
        chat_id, message_id,
        f"🎉 <b>RESELLER ACTIVATED!</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"✅ <b>50% OFF unlocked automatically!</b>\n"
        f"💰 <b>New Wallet Balance:</b> ₹{new_bal:.2f}\n"
        f"📅 <b>Valid For:</b> 30 Days (till {exp_s})\n\n"
        f"💡 Open <b>🛍️ API SHOP</b> — discounted half prices are now active!",
        {
            "inline_keyboard": [
                [{"text": "🛍️ API SHOP (50% OFF)", "callback_data": "shop"}],
                [{"text": "🏠 MAIN MENU", "callback_data": "menu"}],
            ]
        },
    )


# ============================================================
#              BUY FLOW (TELEGRAM)
# ============================================================
def start_buy(chat_id, message_id, cb_id, tg_id, pid, plan):
    p = db_one("SELECT * FROM api_products WHERE id=?", (pid,))
    if not p:
        _tg_answer_cb(cb_id, "Product not found", True)
        return
    if p.get("maintenance"):
        _tg_answer_cb(cb_id, "🔧 Under maintenance", True)
        _tg_edit(
            chat_id, message_id,
            f"🔧 <b>{p['name']}</b>\n\n⚠️ This API is currently <b>under maintenance</b>.",
            back_kb("shop"),
        )
        return
    price = float(p.get(PLAN_COL.get(plan, ""), 0) or 0)
    if price <= 0:
        _tg_answer_cb(cb_id, "This plan is unavailable", True)
        return

    user = ensure_user(tg_id)
    if not user:
        _tg_answer_cb(cb_id, "User error", True)
        return
    is_res = is_active_reseller(user)
    final_price = round(price * 0.5 if is_res else price, 2)
    if user["wallet"] < final_price:
        _tg_answer_cb(cb_id, "Insufficient balance", True)
        _tg_edit(
            chat_id, message_id,
            f"❌ <b>Insufficient Wallet Balance</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
            f"💰 Your balance: <b>₹{user['wallet']:.2f}</b>\n"
            f"🛒 Required: <b>₹{final_price:.2f}</b>\n\n"
            f"➡️ Please add funds first.",
            {
                "inline_keyboard": [
                    [{"text": "💳 ADD FUND", "callback_data": "addfund"}],
                    [{"text": "🏠 MAIN MENU", "callback_data": "menu"}],
                ]
            },
        )
        return

    TG_STATE[tg_id] = {
        "step": "awaiting_buy_name",
        "data": {"pid": pid, "plan": plan, "price": final_price, "is_reseller": is_res},
    }
    _tg_answer_cb(cb_id)
    _tg_edit(
        chat_id, message_id,
        f"✏️ <b>ENTER YOUR KEY NAME / OWNER (BY) NAME</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"📦 <b>API:</b> {p['name']}\n"
        f"📅 <b>Plan:</b> {PLAN_LABEL[plan]}\n"
        f"💰 <b>Price to Pay:</b> ₹{final_price:.2f}{' (50% Reseller OFF)' if is_res else ''}\n\n"
        f"📝 <b>Please type the name you want on the API key / owner (by):</b>\n"
        f"<i>Example: <code>Shayan</code> or <code>MyStore</code></i>",
        {"inline_keyboard": [[{"text": "❌ CANCEL", "callback_data": f"product_{pid}"}]]},
    )


def complete_buy_with_name(chat_id, tg_id, custom_name):
    state = TG_STATE.get(tg_id)
    if not state or state.get("step") != "awaiting_buy_name":
        return
    TG_STATE.pop(tg_id, None)
    data = state["data"]
    pid = data["pid"]
    plan = data["plan"]
    final_price = data["price"]
    custom_name = (custom_name or "").strip()[:40] or BRAND

    p = db_one("SELECT * FROM api_products WHERE id=?", (pid,))
    if not p:
        _tg_send(chat_id, "❌ Product not found")
        return
    if p.get("maintenance"):
        _tg_send(chat_id, "🔧 API is under maintenance")
        return

    user = ensure_user(tg_id)
    key = "FT-" + secrets.token_hex(10).upper()
    days = PLAN_DAYS[plan]
    expires_at = iso(now_utc() + timedelta(days=days)) if plan != "lt" else None
    tools_val = p["endpoints"] if p.get("endpoints") else "all"

    c = _conn()
    try:
        cur = c.execute(
            "UPDATE users SET wallet=ROUND(wallet-?,2) WHERE tg_id=? AND wallet>=?",
            (final_price, tg_id, final_price),
        )
        if cur.rowcount != 1:
            c.rollback()
            _tg_send(chat_id, "❌ Insufficient wallet balance.")
            return
        c.execute(
            "INSERT INTO wallet_txns(tg_id,amount,type,status,description,created_at,source) VALUES (?,?,?,?,?,?,?)",
            (tg_id, final_price, "deduct", "success", f"Purchase: {p['name']} ({PLAN_LABEL[plan]})", iso(now_utc()), "telegram"),
        )
        c.execute(
            "INSERT INTO api_keys(key,name,by_name,tools,created_at,expires_at,req_limit,req_count,status,price,note) "
            "VALUES (?,?,?,?,?,?,5000,0,'active',?,?)",
            (
                key, custom_name, custom_name, tools_val,
                iso(now_utc()), expires_at, final_price,
                f"TG order · {p['name']} ({PLAN_LABEL[plan]}) · by {custom_name}",
            ),
        )
        c.execute(
            "INSERT INTO orders(tg_id,product_id,product_name,plan,amount,api_key,expires_at,status,created_at,source) "
            "VALUES (?,?,?,?,?,?,?,'active',?,'telegram')",
            (tg_id, pid, p["name"], plan, final_price, key, expires_at, iso(now_utc())),
        )
        bal_row = c.execute("SELECT wallet FROM users WHERE tg_id=?", (tg_id,)).fetchone()
        new_balance = float(bal_row[0]) if bal_row else 0.0
        c.commit()
    finally:
        c.close()

    notify_channel(f"@{user.get('username') or 'N/A'}", tg_id, p["name"], final_price, new_balance, key, "telegram")

    exp_str = parse_iso(expires_at).strftime("%d %b %Y · %H:%M UTC") if expires_at else "♾ Lifetime"
    ep_urls = format_endpoints(p)
    ep_html = "\n".join(f"🔗 <code>{u}</code>" for u in ep_urls)
    reseller_note = "\n🎉 <b>Reseller 50% discount applied!</b>" if data.get("is_reseller") else ""

    kb = [[{"text": "📋 COPY API KEY", "copy_text": {"text": key}}]]
    for i, u in enumerate(ep_urls[:2]):
        kb.append([{"text": f"📋 COPY ENDPOINT #{i+1}", "copy_text": {"text": u}}])
    kb.append([{"text": "📦 MY ORDERS", "callback_data": "orders"}, {"text": "🏠 MAIN MENU", "callback_data": "menu"}])

    _tg_send(
        chat_id,
        f"✅ <b>PURCHASE SUCCESSFUL!</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"📦 <b>API:</b> {p['name']}\n"
        f"👤 <b>Owner (by):</b> <b>{custom_name}</b>\n"
        f"📅 <b>Plan:</b> {PLAN_LABEL[plan]}\n"
        f"💰 <b>Paid:</b> ₹{final_price:.2f}{reseller_note}\n"
        f"💳 <b>New Balance:</b> ₹{new_balance:.2f}\n\n"
        f"🔑 <b>API Key:</b>\n<code>{key}</code>\n\n"
        f"🌐 <b>Endpoints (replace YOUR_... with values):</b>\n{ep_html}\n\n"
        f"⏰ <b>Expires:</b> {exp_str}\n"
        f"📊 <b>Limit:</b> 5000 requests\n\n"
        f"<i>💡 Tap 📋 Copy buttons or tap code block to copy.</i>",
        {"inline_keyboard": kb},
    )


# ============================================================
#              ADD FUND · FamPay Gateway (TELEGRAM)
# ============================================================
def start_addfund(chat_id, message_id, cb_id, tg_id, is_photo=False):
    TG_STATE[tg_id] = {"step": "awaiting_fund_amount"}
    _tg_answer_cb(cb_id)
    _tg_edit(
        chat_id, message_id,
        "💳 <b>ADD FUND TO WALLET (FamPay UPI)</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        "💵 <b>Enter amount in ₹</b> (minimum ₹1)\n\n"
        "📝 Example: <code>100</code>\n\n"
        "💡 <i>You'll get a UPI QR code to scan.</i>",
        {"inline_keyboard": [[{"text": "❌ CANCEL", "callback_data": "menu"}]]},
        is_photo=is_photo,
    )


def handle_fund_amount(chat_id, tg_id, text):
    try:
        amt = float(text.replace("₹", "").replace(",", "").strip())
    except Exception:
        _tg_send(chat_id, "❌ Invalid amount. Send a number like <code>100</code>.")
        return
    if amt < 1:
        _tg_send(chat_id, "❌ Minimum amount is ₹1.")
        return
    if amt > 100000:
        _tg_send(chat_id, "❌ Maximum amount is ₹100000.")
        return

    TG_STATE.pop(tg_id, None)
    loading = _tg_send(chat_id, f"⏳ Generating FamPay UPI QR for ₹{amt:.2f}...")

    order_data = fampay_create_order(amt, tg_id, customer_name=f"User {tg_id}")
    if "error" in order_data:
        if loading and loading.get("ok"):
            _tg_delete(chat_id, loading["result"]["message_id"])
        _tg_send(chat_id, f"❌ <b>FamPay error</b>\n\n{order_data['error']}")
        return
    if "qr_url" not in order_data:
        if loading and loading.get("ok"):
            _tg_delete(chat_id, loading["result"]["message_id"])
        _tg_send(chat_id, "❌ Invalid response from FamPay.")
        return

    order_id = order_data["order_id"]
    qr_url = order_data["qr_url"]
    checkout_url = order_data.get("checkout_url", "")
    payable = order_data.get("payable_amount", amt)

    db_write(
        "INSERT INTO wallet_txns(tg_id,amount,type,status,fampay_order_id,description,created_at,source) "
        "VALUES (?,?,?,?,?,?,?,'telegram')",
        (tg_id, amt, "add", "pending", order_id, f"Wallet top-up ₹{amt}", iso(now_utc())),
    )

    if loading and loading.get("ok"):
        _tg_delete(chat_id, loading["result"]["message_id"])

    caption = (
        f"💳 <b>Pay ₹{payable} via FamPay UPI</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"📱 <b>Scan QR with any UPI App</b>\n"
        f"   (GPay · PhonePe · Paytm · BHIM)\n\n"
        f"⏰ <b>Valid for 5 minutes</b>\n"
        f"💡 <i>Wallet credited automatically after payment.</i>"
    )
    kb = []
    if checkout_url:
        kb.append([{"text": "🔗 PAY VIA LINK", "url": checkout_url}])
    if qr_url:
        kb.append([{"text": "📋 COPY QR LINK", "copy_text": {"text": qr_url}}])
    kb.append([{"text": "❌ CANCEL", "callback_data": "menu"}])
    msg = _tg_photo(chat_id, qr_url, caption=caption, reply_markup={"inline_keyboard": kb})
    if not msg or not msg.get("ok"):
        fallback_text = f"💳 <b>Pay ₹{payable}</b>\n\n"
        if checkout_url:
            fallback_text += f"🔗 {checkout_url}\n"
        if qr_url:
            fallback_text += f"🖼 QR: {qr_url}\n"
        msg = _tg_send(chat_id, fallback_text, {"inline_keyboard": kb})
        if not msg or not msg.get("ok"):
            _tg_send(chat_id, "❌ Could not send payment info.")
            return

    sent_mid = msg["result"]["message_id"]
    threading.Thread(
        target=poll_fampay_order,
        args=(chat_id, sent_mid, order_id, amt),
        daemon=True,
    ).start()


def poll_fampay_order(chat_id, message_id, order_id, amount):
    for _ in range(100):
        time.sleep(3)
        res = settle_fampay_order(order_id)
        if res["state"] == "success":
            if res.get("already_credited"):
                return
            paid_amt = res["amount"]
            new_bal = res.get("new_balance", paid_amt)
            utr = res.get("utr", "")
            try:
                _tg_delete(chat_id, message_id)
            except Exception:
                pass
            _tg_send(
                chat_id,
                f"✅ <b>Congratulations! Payment Done!</b>\n"
                f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
                f"💰 <b>Added to Wallet:</b> ₹{paid_amt:.2f}\n"
                f"💳 <b>New Balance:</b> ₹{new_bal:.2f}\n"
                f"🧾 <b>UTR:</b> <code>{utr}</code>\n\n"
                f"🎉 Your ₹{paid_amt:.2f} has been added to your fund!",
                {
                    "inline_keyboard": [
                        [{"text": "🛍️ API SHOP", "callback_data": "shop"}],
                        [{"text": "🏠 MAIN MENU", "callback_data": "menu"}],
                    ]
                },
            )
            return
        if res["state"] in ("expired", "failed"):
            break
    db_write(
        "UPDATE wallet_txns SET status='failed' WHERE fampay_order_id=? AND status='pending'",
        (order_id,),
    )
    try:
        _tg_delete(chat_id, message_id)
    except Exception:
        pass
    _tg_send(
        chat_id,
        "⏰ <b>Payment timeout.</b>\n\n💡 Try again with a fresh QR.",
        {
            "inline_keyboard": [
                [{"text": "💳 ADD FUND", "callback_data": "addfund"}],
                [{"text": "🏠 MAIN MENU", "callback_data": "menu"}],
            ]
        },
    )


# ============================================================
#              ADMIN PANEL (inside Telegram bot)
# ============================================================
def show_admin_menu(chat_id, message_id, tg_id, new=False):
    text = (
        "🔐 <b>ADMIN CONTROL PANEL</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        "🎛️ Manage your API marketplace from Telegram.\n\n"
        "👇 <b>Select an option:</b>"
    )
    if new:
        _tg_send(chat_id, text, admin_menu_kb())
    else:
        _tg_edit(chat_id, message_id, text, admin_menu_kb())


def show_admin_stats(chat_id, message_id):
    total_keys = db_one("SELECT COUNT(*) c FROM api_keys")["c"]
    active_keys = db_one("SELECT COUNT(*) c FROM api_keys WHERE status='active'")["c"]
    total_users = db_one("SELECT COUNT(*) c FROM users")["c"]
    web_users_c = db_one("SELECT COUNT(*) c FROM web_users")["c"]
    total_orders = db_one("SELECT COUNT(*) c FROM orders")["c"]
    total_rev = db_one("SELECT COALESCE(SUM(amount),0) s FROM orders")["s"]
    today = now_utc().date().isoformat()
    today_orders = db_one("SELECT COUNT(*) c FROM orders WHERE substr(created_at,1,10)=?", (today,))["c"]
    today_rev = db_one("SELECT COALESCE(SUM(amount),0) s FROM orders WHERE substr(created_at,1,10)=?", (today,))["s"]
    total_dep = db_one("SELECT COALESCE(SUM(amount),0) s FROM wallet_txns WHERE type='add' AND status='success'")["s"]
    total_res = db_one("SELECT COUNT(*) c FROM users WHERE reseller_status='approved'")["c"]
    maint = "🔧 ON" if is_maintenance() else "🟢 OFF"
    text = (
        f"📊 <b>ADMIN STATISTICS</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"👥 <b>Telegram Users:</b> {total_users}\n"
        f"🌐 <b>Web Store Users:</b> {web_users_c}\n"
        f"📦 <b>Total Orders:</b> {total_orders}\n"
        f"💰 <b>Total Revenue:</b> ₹{total_rev:.2f}\n"
        f"💳 <b>Wallet Deposits:</b> ₹{total_dep:.2f}\n\n"
        f"📅 <b>Today Orders:</b> {today_orders}\n"
        f"💵 <b>Today Revenue:</b> ₹{today_rev:.2f}\n\n"
        f"🔑 <b>Total Keys:</b> {total_keys}\n"
        f"🟢 <b>Active Keys:</b> {active_keys}\n"
        f"💼 <b>TG Resellers:</b> {total_res}\n"
        f"🔧 <b>Maintenance:</b> {maint}"
    )
    _tg_edit(
        chat_id, message_id, text,
        {
            "inline_keyboard": [
                [{"text": "🔄 REFRESH", "callback_data": "adm_stats"}],
                [{"text": "🔐 ADMIN MENU", "callback_data": "adm_menu"}],
            ]
        },
    )


def show_admin_users(chat_id, message_id):
    users = db_fetch("SELECT * FROM users ORDER BY id DESC LIMIT 30")
    if not users:
        _tg_edit(
            chat_id, message_id, "👥 <b>USERS</b>\n\nNo users yet.",
            {"inline_keyboard": [[{"text": "🔐 ADMIN MENU", "callback_data": "adm_menu"}]]},
        )
        return
    lines = [f"👥 <b>USERS (latest {len(users)})</b>", "━━━━━━━━━━━━━━━━━━━━━━━━━━"]
    kb = []
    row = []
    for u in users:
        lines.append(f"🆔 <code>{u['tg_id']}</code> · @{u['username'] or 'N/A'} · ₹{u['wallet']:.2f}")
        row.append({"text": f"👤 {u['username'] or u['tg_id']} · ₹{u['wallet']:.0f}", "callback_data": f"adm_user_{u['tg_id']}"})
        if len(row) == 2:
            kb.append(row)
            row = []
    if row:
        kb.append(row)
    kb.append([{"text": "🔐 ADMIN MENU", "callback_data": "adm_menu"}])
    _tg_edit(chat_id, message_id, "\n".join(lines)[:3900], {"inline_keyboard": kb})


def show_admin_user(chat_id, message_id, uid):
    u = db_one("SELECT * FROM users WHERE tg_id=?", (uid,))
    if not u:
        _tg_edit(
            chat_id, message_id, "❌ User not found",
            {"inline_keyboard": [[{"text": "🔐 ADMIN MENU", "callback_data": "adm_menu"}]]},
        )
        return
    u = refresh_user_reseller_status(u)
    orders = db_one("SELECT COUNT(*) c FROM orders WHERE tg_id=?", (uid,))["c"]
    rexp = parse_iso(u.get("reseller_expires_at"))
    res_txt = f"{u['reseller_status']} ({rexp.strftime('%d %b %Y') if rexp else '—'})"
    text = (
        f"👤 <b>USER DETAIL</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"🆔 <b>TG ID:</b> <code>{u['tg_id']}</code>\n"
        f"📛 <b>Username:</b> @{u['username'] or 'N/A'}\n"
        f"👋 <b>Name:</b> {u['first_name'] or 'N/A'}\n"
        f"💰 <b>Wallet:</b> ₹{u['wallet']:.2f}\n"
        f"💼 <b>Reseller:</b> {res_txt}\n"
        f"📦 <b>Orders:</b> {orders}\n"
        f"📅 <b>Joined:</b> {u['created_at'][:10]}"
    )
    kb = [
        [{"text": "➕ ADD FUND", "callback_data": f"adm_user_addfund_{uid}"}],
        [{"text": "➖ REMOVE FUND", "callback_data": f"adm_user_rmfund_{uid}"}],
    ]
    if u["reseller_status"] == "approved":
        kb.append([{"text": "❌ REMOVE RESELLER", "callback_data": f"adm_res_remove_{uid}"}])
    kb.append([{"text": "« USERS", "callback_data": "adm_users"}])
    kb.append([{"text": "🔐 ADMIN MENU", "callback_data": "adm_menu"}])
    _tg_edit(chat_id, message_id, text, {"inline_keyboard": kb})


def prompt_user_fund(chat_id, message_id, tg_id, uid, action):
    u = db_one("SELECT * FROM users WHERE tg_id=?", (uid,))
    if not u:
        _tg_edit(chat_id, message_id, "❌ User not found", back_kb("adm_menu"))
        return
    TG_STATE[tg_id] = {"step": f"adm_{action}fund_amount", "data": {"uid": uid}}
    emoji = "➕" if action == "add" else "➖"
    _tg_edit(
        chat_id, message_id,
        f"{emoji} <b>{'ADD' if action=='add' else 'REMOVE'} FUND</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"👤 <b>User:</b> @{u['username'] or uid}\n"
        f"💰 <b>Current wallet:</b> ₹{u['wallet']:.2f}\n\n"
        f"💵 <b>Send the amount (₹):</b>",
        {"inline_keyboard": [[{"text": "❌ CANCEL", "callback_data": f"adm_user_{uid}"}]]},
    )


def show_admin_products(chat_id, message_id):
    products = db_fetch("SELECT * FROM api_products ORDER BY id")
    if not products:
        _tg_edit(
            chat_id, message_id, "📦 <b>ALL PRODUCTS</b>\n\nNo products yet.",
            {"inline_keyboard": [[{"text": "🔐 ADMIN MENU", "callback_data": "adm_menu"}]]},
        )
        return
    text = (
        f"📦 <b>ALL PRODUCTS ({len(products)})</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"👇 <b>Select any API below to edit prices / maintenance:</b>"
    )
    kb = []
    for p in products:
        emo = _tool_emoji_from_endpoint(p.get("endpoints"))
        icon = "🔧" if p.get("maintenance") else ("🟢" if p["status"] == "active" else "🔴")
        kb.append([{"text": f"{icon} {emo} {p['name']}", "callback_data": f"adm_prod_{p['id']}"}])
    kb.append([{"text": "⚡ APPLY ALL DEFAULT PRICES", "callback_data": "adm_apply_prices"}])
    kb.append([{"text": "🔐 ADMIN MENU", "callback_data": "adm_menu"}])
    _tg_edit(chat_id, message_id, text, {"inline_keyboard": kb})


def show_admin_product(chat_id, message_id, pid):
    p = db_one("SELECT * FROM api_products WHERE id=?", (pid,))
    if not p:
        _tg_edit(chat_id, message_id, "❌ Product not found", back_kb("adm_products"))
        return
    ep = format_endpoints_html(p)
    maint = "🔧 ON" if p.get("maintenance") else "🟢 OFF"
    emo = _tool_emoji_from_endpoint(p.get("endpoints"))
    text = (
        f"{emo} <b>{p['name']}</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"🆔 <b>ID:</b> {p['id']}\n"
        f"📝 <b>Description:</b> {p.get('description') or 'N/A'}\n"
        f"🔗 <b>Endpoint ID:</b> <code>{p.get('endpoints') or 'all'}</code>\n"
        f"🔧 <b>Maintenance:</b> {maint}\n"
        f"📊 <b>Status:</b> {p['status']}\n\n"
        f"💵 <b>Plans & Prices:</b>\n"
        f"   📅 1 Day: ₹{p['price_1d']:.0f}\n"
        f"   🗓 1 Week: ₹{p['price_1w']:.0f}\n"
        f"   📆 1 Month: ₹{p['price_1m']:.0f}\n"
        f"   🗓 3 Months: ₹{p['price_3m']:.0f}\n"
        f"   ♾ Lifetime: ₹{p['price_lt']:.0f}\n\n"
        f"🌐 <b>Full Endpoint:</b>\n{ep}"
    )
    kb = [
        [{"text": "🔧 TOGGLE MAINTENANCE", "callback_data": f"adm_prod_maint_{pid}"}],
        [{"text": "💲 EDIT PRICES", "callback_data": f"adm_prod_price_{pid}"}],
        [{"text": "🔄 TOGGLE ACTIVE", "callback_data": f"adm_prod_status_{pid}"}],
        [{"text": "🗑 DELETE PRODUCT", "callback_data": f"adm_prod_del_{pid}"}],
        [{"text": "« ALL PRODUCTS", "callback_data": "adm_products"}],
        [{"text": "🔐 ADMIN MENU", "callback_data": "adm_menu"}],
    ]
    _tg_edit(chat_id, message_id, text, {"inline_keyboard": kb})


def admin_toggle_product_maint(chat_id, message_id, pid):
    p = db_one("SELECT * FROM api_products WHERE id=?", (pid,))
    if not p:
        return
    new_val = 0 if p.get("maintenance") else 1
    db_write("UPDATE api_products SET maintenance=? WHERE id=?", (new_val, pid))
    show_admin_product(chat_id, message_id, pid)


def admin_toggle_product_status(chat_id, message_id, pid):
    p = db_one("SELECT * FROM api_products WHERE id=?", (pid,))
    if not p:
        return
    new_val = "inactive" if p["status"] == "active" else "active"
    db_write("UPDATE api_products SET status=? WHERE id=?", (new_val, pid))
    show_admin_product(chat_id, message_id, pid)


def admin_delete_product(chat_id, message_id, pid):
    db_write("DELETE FROM api_products WHERE id=?", (pid,))
    show_admin_products(chat_id, message_id)


def prompt_product_price(chat_id, message_id, tg_id, pid):
    TG_STATE[tg_id] = {"step": "adm_editprice", "data": {"pid": pid}}
    _tg_edit(
        chat_id, message_id,
        "💲 <b>EDIT PRODUCT PRICES</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        "📝 <b>Send prices</b> in format:\n"
        "<code>1d=15 1w=50 1m=120 3m=300 lt=900</code>\n\n"
        "🎯 Use <code>0</code> to hide a plan.",
        {"inline_keyboard": [[{"text": "❌ CANCEL", "callback_data": f"adm_prod_{pid}"}]]},
    )


def _process_product_price(chat_id, pid, text):
    p = db_one("SELECT * FROM api_products WHERE id=?", (pid,))
    if not p:
        _tg_send(chat_id, "❌ Product not found")
        return
    updates = {}
    for token in text.split():
        if "=" not in token:
            continue
        k, v = token.split("=", 1)
        k = k.strip().lower()
        try:
            v = float(v)
        except Exception:
            continue
        if k in ("1d", "1day"):
            updates["price_1d"] = v
        elif k in ("1w", "1week"):
            updates["price_1w"] = v
        elif k in ("1m", "1month"):
            updates["price_1m"] = v
        elif k in ("3m", "3months"):
            updates["price_3m"] = v
        elif k in ("lt", "lifetime"):
            updates["price_lt"] = v
    if not updates:
        _tg_send(chat_id, "❌ Invalid format. Send like <code>1w=50 1m=120 3m=300 lt=900</code>")
        return
    sets = ", ".join(f"{k}=?" for k in updates)
    db_write(f"UPDATE api_products SET {sets} WHERE id=?", tuple(updates.values()) + (pid,))
    _tg_send(chat_id, "✅ <b>Prices updated!</b>\n\n" + "\n".join(f"   {k}: ₹{v:.0f}" for k, v in updates.items()))


def show_admin_resellers(chat_id, message_id):
    rows = db_fetch("SELECT * FROM users WHERE reseller_status='approved' ORDER BY id DESC")
    if not rows:
        _tg_edit(
            chat_id, message_id, "💼 <b>ACTIVE RESELLERS</b>\n\n📭 No active resellers.",
            {"inline_keyboard": [[{"text": "🔐 ADMIN MENU", "callback_data": "adm_menu"}]]},
        )
        return
    lines = ["💼 <b>ACTIVE RESELLERS</b>", "━━━━━━━━━━━━━━━━━━━━━━━━━━"]
    kb = []
    for u in rows:
        exp = parse_iso(u.get("reseller_expires_at"))
        exp_s = exp.strftime("%d %b %Y") if exp else "—"
        status = "🟢 ACTIVE" if is_active_reseller(u) else "🔴 EXPIRED"
        lines.append(f"\n👤 @{u['username'] or 'N/A'} · 🆔 <code>{u['tg_id']}</code>\n   {status} · Exp: {exp_s}")
        kb.append([{"text": f"❌ REMOVE @{u['username'] or u['tg_id']}", "callback_data": f"adm_res_remove_{u['tg_id']}"}])
    kb.append([{"text": "🔐 ADMIN MENU", "callback_data": "adm_menu"}])
    _tg_edit(chat_id, message_id, "\n".join(lines)[:3900], {"inline_keyboard": kb})


def admin_remove_reseller(chat_id, message_id, uid):
    db_write("UPDATE users SET reseller_status='none', reseller_expires_at=NULL WHERE tg_id=?", (uid,))
    try:
        _tg_send(uid, "⚠️ <b>Your Reseller Status has been removed by Admin.</b>\n\nYou will now see normal API prices.")
    except Exception:
        pass
    show_admin_resellers(chat_id, message_id)


def prompt_admin_broadcast(chat_id, message_id, tg_id):
    TG_STATE[tg_id] = {"step": "adm_broadcast"}
    _tg_edit(
        chat_id, message_id,
        "📢 <b>BROADCAST MESSAGE</b>\n━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n📝 <b>Send the message text</b> to broadcast to all users:",
        {"inline_keyboard": [[{"text": "❌ CANCEL", "callback_data": "adm_menu"}]]},
    )


def _process_admin_broadcast(chat_id, text):
    users = db_fetch("SELECT tg_id FROM users")
    sent = 0
    failed = 0
    for u in users:
        try:
            r = _tg_send(u["tg_id"], text)
            if r and r.get("ok"):
                sent += 1
            else:
                failed += 1
        except Exception:
            failed += 1
        time.sleep(0.05)
    _tg_send(
        chat_id,
        f"✅ <b>Broadcast done</b>\n\n📤 Sent: {sent}\n❌ Failed: {failed}",
        {"inline_keyboard": [[{"text": "🔐 ADMIN MENU", "callback_data": "adm_menu"}]]},
    )


def show_admin_tutorials(chat_id, message_id):
    rows = db_fetch("SELECT * FROM tutorials ORDER BY id DESC")
    if not rows:
        _tg_edit(
            chat_id, message_id,
            "🎬 <b>TUTORIALS</b>\n\n📭 No tutorial videos.\n\n💡 Send a video while in admin chat to upload.",
            {"inline_keyboard": [[{"text": "🔐 ADMIN MENU", "callback_data": "adm_menu"}]]},
        )
        return
    lines = ["🎬 <b>TUTORIALS</b>", "━━━━━━━━━━━━━━━━━━━━━━━━━━"]
    kb = []
    for r in rows[:10]:
        lines.append(f"\n🎥 <b>{r['title']}</b> · {r['created_at'][:10]}")
        kb.append([{"text": f"🗑 DELETE: {r['title'][:30]}", "callback_data": f"adm_tut_del_{r['id']}"}])
    kb.append([{"text": "🔐 ADMIN MENU", "callback_data": "adm_menu"}])
    _tg_edit(chat_id, message_id, "\n".join(lines), {"inline_keyboard": kb})


def admin_delete_tutorial(chat_id, message_id, tid):
    db_write("DELETE FROM tutorials WHERE id=?", (tid,))
    show_admin_tutorials(chat_id, message_id)


def show_admin_settings(chat_id, message_id):
    text = (
        f"⚙️ <b>SETTINGS</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"🔧 <b>Maintenance:</b> {'🔴 ON' if is_maintenance() else '🟢 OFF'}\n"
        f"💼 <b>Reseller Price:</b> ₹{get_setting('reseller_price','149')}\n"
        f"🆘 <b>Support:</b> @{get_support_username()}\n"
        f"📢 <b>Channel:</b> {get_channel_id() or 'Not set'}\n"
        f"🌐 <b>Web Store:</b> {_public_base()}\n"
        f"💳 <b>FamPay:</b> {'✅ Configured' if get_fampay_key() else '❌ Missing'}\n\n"
        f"💡 <i>Use web admin panel (/api/admin) for full settings.</i>"
    )
    _tg_edit(
        chat_id, message_id, text,
        {
            "inline_keyboard": [
                [{"text": "🔧 TOGGLE MAINTENANCE", "callback_data": "adm_maint"}],
                [{"text": "🔐 ADMIN MENU", "callback_data": "adm_menu"}],
            ]
        },
    )


def admin_toggle_maint(chat_id, message_id):
    new_val = "0" if is_maintenance() else "1"
    set_setting("maintenance_mode", new_val)
    _tg_edit(
        chat_id, message_id,
        f"🔧 <b>Maintenance Mode:</b> {'🔴 ON' if new_val == '1' else '🟢 OFF'}",
        {"inline_keyboard": [[{"text": "🔐 ADMIN MENU", "callback_data": "adm_menu"}]]},
    )


# ============================================================
#              MASTER UPDATE DISPATCHER
# ============================================================
def tg_handle_update(update):
    TG_BOT_INFO["last_update_at"] = iso(now_utc())

    if "callback_query" in update:
        cb = update["callback_query"]
        cb_id = cb["id"]
        msg_obj = cb["message"]
        chat_id = msg_obj["chat"]["id"]
        message_id = msg_obj["message_id"]
        is_photo = bool(msg_obj.get("photo") or msg_obj.get("document") or msg_obj.get("video"))
        data = cb["data"]
        user = cb["from"]
        tg_id = user["id"]
        ensure_user(tg_id, user.get("username", ""), user.get("first_name", ""))

        if is_maintenance() and not is_admin_user(chat_id):
            _tg_answer_cb(cb_id, "🔧 Bot under maintenance", True)
            _tg_edit(chat_id, message_id, "🔧 <b>Bot is under maintenance.</b>\n\nPlease try again later.", is_photo=is_photo)
            return

        if data.startswith("adm_") and not is_admin_user(chat_id):
            _tg_answer_cb(cb_id, "⛔ Admin only", True)
            return

        if data == "menu":
            _tg_answer_cb(cb_id)
            _tg_edit(chat_id, message_id, WELCOME_TEXT, main_menu_kb(tg_id), is_photo=is_photo)
        elif data == "shop":
            _tg_answer_cb(cb_id)
            user_row = ensure_user(tg_id)
            res_note = "\n🎉 <b>Reseller 50% OFF applied!</b>" if is_active_reseller(user_row) else ""
            _tg_edit(
                chat_id, message_id,
                f"🛍️ <b>API SHOP</b>\n━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n📡 <b>{TOTAL_TOOLS} APIs Available</b>{res_note}\n👇 Select an API:",
                shop_kb(tg_id), is_photo=is_photo,
            )
        elif data == "profile":
            _tg_answer_cb(cb_id)
            show_profile(chat_id, message_id, tg_id, is_photo=is_photo)
        elif data == "orders":
            _tg_answer_cb(cb_id)
            show_orders(chat_id, message_id, tg_id, is_photo=is_photo)
        elif data == "wallet":
            _tg_answer_cb(cb_id)
            show_wallet(chat_id, message_id, tg_id, is_photo=is_photo)
        elif data == "wallet_history":
            _tg_answer_cb(cb_id)
            show_wallet_history(chat_id, message_id, tg_id)
        elif data == "addfund":
            start_addfund(chat_id, message_id, cb_id, tg_id, is_photo=is_photo)
        elif data == "howto":
            _tg_answer_cb(cb_id)
            _tg_edit(chat_id, message_id, HOWTO_TEXT, back_kb("menu"), is_photo=is_photo)
        elif data == "tutorial":
            _tg_answer_cb(cb_id)
            show_tutorial(chat_id, message_id)
        elif data == "support":
            _tg_answer_cb(cb_id)
            show_support(chat_id, message_id, is_photo=is_photo)
        elif data == "reseller":
            _tg_answer_cb(cb_id)
            show_reseller(chat_id, message_id, tg_id)
        elif data == "reseller_apply":
            handle_reseller_apply(chat_id, message_id, cb_id, tg_id)
        elif data == "noop":
            _tg_answer_cb(cb_id)
        elif data.startswith("order_stop_"):
            oid = int(data.split("_")[-1])
            o = db_one("SELECT * FROM orders WHERE id=? AND tg_id=?", (oid, tg_id))
            if o:
                db_write("UPDATE orders SET status='stopped' WHERE id=?", (oid,))
                db_write("UPDATE api_keys SET status='suspended' WHERE key=?", (o["api_key"],))
                _tg_answer_cb(cb_id, "⏸ API Stopped", True)
                show_orders(chat_id, message_id, tg_id)
        elif data.startswith("order_start_"):
            oid = int(data.split("_")[-1])
            o = db_one("SELECT * FROM orders WHERE id=? AND tg_id=?", (oid, tg_id))
            if o:
                db_write("UPDATE orders SET status='active' WHERE id=?", (oid,))
                db_write("UPDATE api_keys SET status='active' WHERE key=?", (o["api_key"],))
                _tg_answer_cb(cb_id, "▶️ API Restarted", True)
                show_orders(chat_id, message_id, tg_id)
        elif data.startswith("product_"):
            _tg_answer_cb(cb_id)
            pid = int(data.split("_")[1])
            p = db_one("SELECT * FROM api_products WHERE id=?", (pid,))
            if not p:
                _tg_edit(chat_id, message_id, "Product not found", back_kb("shop"))
                return
            emo = _tool_emoji_from_endpoint(p.get("endpoints"))
            if p.get("maintenance"):
                _tg_edit(
                    chat_id, message_id,
                    f"🔧 <b>{emo} {p['name']}</b>\n━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
                    f"⚠️ This API is currently <b>under maintenance</b>.\n\nPlease try again later.",
                    back_kb("shop"),
                )
                return
            ep = format_endpoints_html(p)
            desc = p.get("description") or "No description"
            user_row = ensure_user(tg_id)
            res_note = "\n🎉 <b>Reseller 50% OFF applied below!</b>" if is_active_reseller(user_row) else ""
            text = (
                f"{emo} <b>{p['name']}</b>\n"
                f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
                f"📝 {desc}\n\n"
                f"🔗 <b>Full Endpoint:</b>\n{ep}\n\n"
                f"📊 <b>Limit:</b> 5000 requests{res_note}\n\n"
                f"👇 <b>Choose a plan:</b>"
            )
            _tg_edit(chat_id, message_id, text, product_kb(pid, tg_id))
        elif data.startswith("buy_"):
            parts = data.split("_")
            start_buy(chat_id, message_id, cb_id, tg_id, int(parts[1]), parts[2])
        elif data == "adm_menu":
            _tg_answer_cb(cb_id)
            show_admin_menu(chat_id, message_id, tg_id)
        elif data == "adm_stats":
            _tg_answer_cb(cb_id)
            show_admin_stats(chat_id, message_id)
        elif data == "adm_users":
            _tg_answer_cb(cb_id)
            show_admin_users(chat_id, message_id)
        elif data == "adm_products":
            _tg_answer_cb(cb_id)
            show_admin_products(chat_id, message_id)
        elif data == "adm_apply_prices":
            _tg_answer_cb(cb_id, "Applying...")
            n = apply_default_prices(force=True)
            _tg_send(
                chat_id,
                f"✅ <b>DEFAULT PRICES APPLIED</b>\n━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
                f"📦 Updated: <b>{n}</b> APIs\n\n💵 1D · 1W · 1M · 3M · Lifetime set for all tiers.",
                admin_menu_kb(),
            )
        elif data == "adm_resellers":
            _tg_answer_cb(cb_id)
            show_admin_resellers(chat_id, message_id)
        elif data.startswith("adm_res_remove_"):
            _tg_answer_cb(cb_id)
            admin_remove_reseller(chat_id, message_id, int(data.split("_")[-1]))
        elif data == "adm_wallet":
            _tg_answer_cb(cb_id)
            _tg_edit(
                chat_id, message_id,
                "💰 <b>WALLET MANAGEMENT</b>\n\n👉 Go to 👥 USERS → select user → Add/Remove Fund.",
                {"inline_keyboard": [[{"text": "👥 USERS", "callback_data": "adm_users"}], [{"text": "🔐 ADMIN MENU", "callback_data": "adm_menu"}]]},
            )
        elif data == "adm_broadcast":
            _tg_answer_cb(cb_id)
            prompt_admin_broadcast(chat_id, message_id, tg_id)
        elif data == "adm_tutorials":
            _tg_answer_cb(cb_id)
            show_admin_tutorials(chat_id, message_id)
        elif data == "adm_settings":
            _tg_answer_cb(cb_id)
            show_admin_settings(chat_id, message_id)
        elif data == "adm_maint":
            _tg_answer_cb(cb_id)
            admin_toggle_maint(chat_id, message_id)
        elif data == "adm_close":
            _tg_answer_cb(cb_id)
            _tg_delete(chat_id, message_id)
        elif data.startswith("adm_user_addfund_"):
            _tg_answer_cb(cb_id)
            prompt_user_fund(chat_id, message_id, tg_id, int(data.split("_")[-1]), "add")
        elif data.startswith("adm_user_rmfund_"):
            _tg_answer_cb(cb_id)
            prompt_user_fund(chat_id, message_id, tg_id, int(data.split("_")[-1]), "deduct")
        elif data.startswith("adm_user_"):
            _tg_answer_cb(cb_id)
            show_admin_user(chat_id, message_id, int(data.split("_")[-1]))
        elif data.startswith("adm_prod_maint_"):
            _tg_answer_cb(cb_id)
            admin_toggle_product_maint(chat_id, message_id, int(data.split("_")[-1]))
        elif data.startswith("adm_prod_status_"):
            _tg_answer_cb(cb_id)
            admin_toggle_product_status(chat_id, message_id, int(data.split("_")[-1]))
        elif data.startswith("adm_prod_del_"):
            _tg_answer_cb(cb_id)
            admin_delete_product(chat_id, message_id, int(data.split("_")[-1]))
        elif data.startswith("adm_prod_price_"):
            _tg_answer_cb(cb_id)
            prompt_product_price(chat_id, message_id, tg_id, int(data.split("_")[-1]))
        elif data.startswith("adm_prod_"):
            _tg_answer_cb(cb_id)
            show_admin_product(chat_id, message_id, int(data.split("_")[-1]))
        elif data.startswith("adm_tut_del_"):
            _tg_answer_cb(cb_id)
            admin_delete_tutorial(chat_id, message_id, int(data.split("_")[-1]))
        else:
            _tg_answer_cb(cb_id)
        return

    msg = update.get("message") or update.get("edited_message")
    if not msg:
        return
    chat = msg.get("chat") or {}
    chat_id = chat.get("id")
    text = (msg.get("text") or "").strip()
    user = msg.get("from") or {}
    tg_id = user.get("id")
    if not chat_id or not tg_id:
        return
    ensure_user(tg_id, user.get("username", ""), user.get("first_name", ""))

    low = text.lower()
    if "@" in low:
        low = low.split("@")[0]

    if low == "/admin":
        if not is_admin_user(chat_id):
            _tg_send(chat_id, "⛔ <b>Admin only.</b>")
            return
        show_admin_menu(chat_id, None, tg_id, new=True)
        return
    if low == "/generate_key" or low.startswith("/generate_key "):
        if not is_admin_user(chat_id):
            return
        parts = text.split()
        if len(parts) < 4:
            _tg_send(chat_id, "❗ Usage: <code>/generate_key [password] [username] [time]</code>")
            return
        if parts[1] != ADMIN_PASS:
            _tg_send(chat_id, "❌ Wrong admin password.")
            return
        ok, m = _create_member(parts[2], "", parts[3])
        _tg_send(chat_id, m)
        return
    if low == "/listmembers" and is_admin_user(chat_id):
        rows = db_fetch("SELECT username,status,expires_at FROM members ORDER BY id DESC LIMIT 10")
        if not rows:
            _tg_send(chat_id, "No members yet.")
            return
        lines = ["👥 <b>Members:</b>"]
        for r in rows:
            exp = parse_iso(r["expires_at"])
            exp_s = exp.strftime("%d %b %Y") if exp else "never"
            lines.append(f"• <code>{r['username']}</code> · {r['status']} · exp {exp_s}")
        _tg_send(chat_id, "\n".join(lines))
        return
    if low == "/cancel":
        TG_STATE.pop(tg_id, None)
        _tg_send(chat_id, "❌ Cancelled.")
        return

    if low == "/start":
        if is_maintenance() and not is_admin_user(chat_id):
            _tg_send(chat_id, "🔧 <b>Bot is under maintenance.</b>")
            return
        fire = _tg_send(chat_id, "🔥")
        time.sleep(0.8)
        if fire and fire.get("ok"):
            try:
                _tg_delete(chat_id, fire["result"]["message_id"])
            except Exception:
                pass
        _tg_send(chat_id, WELCOME_TEXT, main_menu_kb(tg_id))
        return
    if low in ("/menu", "/help"):
        if is_maintenance() and not is_admin_user(chat_id):
            _tg_send(chat_id, "🔧 <b>Bot is under maintenance.</b>")
            return
        _tg_send(chat_id, WELCOME_TEXT, main_menu_kb(tg_id))
        return

    if is_admin_user(chat_id) and msg.get("video"):
        file_id = msg["video"]["file_id"]
        caption = msg.get("caption") or "Purchase Tutorial"
        db_write(
            "INSERT INTO tutorials(title,file_id,file_type,created_at) VALUES (?,?,?,?)",
            (caption[:80], file_id, "video", iso(now_utc())),
        )
        _tg_send(chat_id, "✅ <b>Tutorial video saved!</b>\n\n💡 Users can now see it in 🎬 PURCHASE TUTORIAL.")
        return

    state = TG_STATE.get(tg_id)
    if state:
        step = state.get("step", "")
        if step == "awaiting_fund_amount":
            handle_fund_amount(chat_id, tg_id, text)
            return
        if step == "awaiting_buy_name":
            complete_buy_with_name(chat_id, tg_id, text)
            return
        if step == "adm_addfund_amount":
            try:
                amt = float(text.replace("₹", "").strip())
            except Exception:
                _tg_send(chat_id, "❌ Invalid amount")
                return
            uid = state["data"]["uid"]
            u = db_one("SELECT * FROM users WHERE tg_id=?", (uid,))
            new_bal = round((u["wallet"] if u else 0) + amt, 2)
            db_write("UPDATE users SET wallet=? WHERE tg_id=?", (new_bal, uid))
            db_write(
                "INSERT INTO wallet_txns(tg_id,amount,type,status,description,created_at,source) VALUES (?,?,?,?,?,?,'telegram')",
                (uid, amt, "add", "success", "Admin manual add", iso(now_utc())),
            )
            try:
                _tg_send(uid, f"📥 <b>Wallet Credited</b>\n\n💰 +₹{amt:.2f}\n💳 Balance: ₹{new_bal:.2f}")
            except Exception:
                pass
            TG_STATE.pop(tg_id, None)
            _tg_send(chat_id, f"✅ <b>₹{amt:.2f} added</b>\n\n💳 New balance: ₹{new_bal:.2f}")
            return
        if step == "adm_deductfund_amount":
            try:
                amt = float(text.replace("₹", "").strip())
            except Exception:
                _tg_send(chat_id, "❌ Invalid amount")
                return
            uid = state["data"]["uid"]
            u = db_one("SELECT * FROM users WHERE tg_id=?", (uid,))
            new_bal = round(max(0, (u["wallet"] if u else 0) - amt), 2)
            db_write("UPDATE users SET wallet=? WHERE tg_id=?", (new_bal, uid))
            db_write(
                "INSERT INTO wallet_txns(tg_id,amount,type,status,description,created_at,source) VALUES (?,?,?,?,?,?,'telegram')",
                (uid, amt, "deduct", "success", "Admin manual deduct", iso(now_utc())),
            )
            try:
                _tg_send(uid, f"📤 <b>Wallet Debited</b>\n\n💰 -₹{amt:.2f}\n💳 Balance: ₹{new_bal:.2f}")
            except Exception:
                pass
            TG_STATE.pop(tg_id, None)
            _tg_send(chat_id, f"✅ <b>₹{amt:.2f} removed</b>\n\n💳 New balance: ₹{new_bal:.2f}")
            return
        if step == "adm_broadcast":
            TG_STATE.pop(tg_id, None)
            _process_admin_broadcast(chat_id, text)
            return
        if step == "adm_editprice":
            pid = state["data"]["pid"]
            TG_STATE.pop(tg_id, None)
            _process_product_price(chat_id, pid, text)
            return

    if is_maintenance() and not is_admin_user(chat_id):
        _tg_send(chat_id, "🔧 <b>Bot is under maintenance.</b>")
        return
    _tg_send(chat_id, WELCOME_TEXT, main_menu_kb(tg_id))


# ============================================================
#              WEBHOOK + FIXED AUTO-START POLLER
# ============================================================
@app.route("/telegram/webhook", methods=["POST"])
def telegram_webhook():
    secret = get_bot_secret()
    if secret and request.headers.get("X-Telegram-Bot-Api-Secret-Token", "") != secret:
        return ("Unauthorized", 401)
    try:
        TG_BOT_INFO["mode"] = "webhook"
        tg_handle_update(request.get_json(silent=True) or {})
    except Exception as e:
        TG_BOT_INFO["last_error"] = f"webhook: {e}"
        print(f"[bot] webhook err: {e}")
    return ("ok", 200)


def _acquire_poller_file_lock():
    """Prevents multiple Gunicorn workers from polling the same bot token (409 Conflict)."""
    global TG_FILE_LOCK_HANDLE
    if fcntl is None:
        return True
    try:
        lock_path = "/tmp/shayan_tg_poller.lock"
        fh = open(lock_path, "w")
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        fh.write(str(os.getpid()))
        fh.flush()
        TG_FILE_LOCK_HANDLE = fh
        return True
    except BlockingIOError:
        return False
    except Exception:
        return True


def _bot_poller():
    global TG_OFFSET, TG_POLL_RUNNING
    try:
        time.sleep(1)
        token = get_bot_token()
        if not token:
            TG_BOT_INFO["last_error"] = "No bot token configured"
            TG_BOT_INFO["mode"] = "stopped"
            print("[bot] No token — poller NOT started.")
            return

        # Verify token & clear any stale webhook
        try:
            me = requests.get(f"https://api.telegram.org/bot{token}/getMe", timeout=15).json()
            if not me.get("ok"):
                TG_BOT_INFO["last_error"] = f"Invalid token: {me.get('description', 'getMe failed')}"
                TG_BOT_INFO["mode"] = "error"
                print(f"[bot] Token verification failed: {TG_BOT_INFO['last_error']}")
                return
            TG_BOT_INFO["username"] = (me.get("result") or {}).get("username", "")
            requests.post(
                f"https://api.telegram.org/bot{token}/deleteWebhook",
                json={"drop_pending_updates": False},
                timeout=10,
            )
        except Exception as e:
            TG_BOT_INFO["last_error"] = f"Startup error: {e}"
            print(f"[bot] startup err: {e}")

        TG_BOT_INFO["started_at"] = iso(now_utc())
        TG_BOT_INFO["mode"] = "polling"
        TG_BOT_INFO["last_error"] = ""
        print(f"[bot] Polling started for @{TG_BOT_INFO['username']} (token ...{token[-6:]})")

        while TG_POLL_RUNNING:
            # Re-read token in case admin updated it live
            cur_token = get_bot_token()
            if not cur_token:
                TG_BOT_INFO["last_error"] = "Token removed"
                break
            token = cur_token
            try:
                r = requests.get(
                    f"https://api.telegram.org/bot{token}/getUpdates",
                    params={
                        "offset": TG_OFFSET,
                        "timeout": 25,
                        "allowed_updates": json.dumps(["message", "callback_query"]),
                    },
                    timeout=35,
                )
                TG_BOT_INFO["poll_cycles"] += 1
                data = r.json()
                if not data.get("ok"):
                    desc = data.get("description", "unknown")
                    err_code = data.get("error_code", 0)
                    TG_BOT_INFO["last_error"] = f"getUpdates ({err_code}): {desc}"
                    print(f"[bot] err {err_code}: {desc}")
                    if err_code == 409:
                        # Another instance is polling or webhook is active
                        try:
                            requests.post(
                                f"https://api.telegram.org/bot{token}/deleteWebhook",
                                json={"drop_pending_updates": False},
                                timeout=10,
                            )
                        except Exception:
                            pass
                        time.sleep(12)
                    elif err_code == 401:
                        TG_BOT_INFO["mode"] = "error"
                        break
                    else:
                        time.sleep(5)
                    continue
                if TG_BOT_INFO["last_error"].startswith("getUpdates"):
                    TG_BOT_INFO["last_error"] = ""
                for upd in data.get("result", []):
                    TG_OFFSET = max(TG_OFFSET, upd.get("update_id", 0) + 1)
                    try:
                        tg_handle_update(upd)
                    except Exception as e:
                        TG_BOT_INFO["last_error"] = f"handle: {e}"
                        print(f"[bot] handle err: {e}")
            except requests.Timeout:
                continue
            except Exception as e:
                TG_BOT_INFO["last_error"] = f"loop: {e}"
                print(f"[bot] loop err: {e}")
                time.sleep(5)
    finally:
        TG_POLL_RUNNING = False
        if TG_BOT_INFO["mode"] == "polling":
            TG_BOT_INFO["mode"] = "stopped"


def start_bot_thread(force_restart=False):
    """Thread-safe + cross-worker safe poller launcher."""
    global TG_POLL_RUNNING
    with TG_LOCK:
        if TG_POLL_RUNNING and not force_restart:
            return False
        if force_restart and TG_POLL_RUNNING:
            TG_POLL_RUNNING = False
            time.sleep(0.3)
        if not get_bot_token():
            TG_BOT_INFO["last_error"] = "No bot token configured"
            return False
        if not _acquire_poller_file_lock():
            TG_BOT_INFO["mode"] = "managed-by-other-worker"
            print("[bot] Poller already running in another worker process.")
            return False
        TG_POLL_RUNNING = True
        t = threading.Thread(target=_bot_poller, daemon=True, name="tg-poller")
        t.start()
        return True


# FIX: Auto-start Telegram bot even when launched via Gunicorn / Railway / Render!
def _init_runtime():
    if os.environ.get("DISABLE_BOT_POLLER") == "1":
        return
    if get_bot_token():
        start_bot_thread()


# ============================================================
#              WEB STOREFRONT (/) & API INDEX (/api)
# ============================================================
@app.route("/")
def store_home():
    """Public normal-price API marketplace storefront."""
    return Response(STORE_HTML, content_type="text/html")


@app.route("/shop")
def store_redirect():
    return redirect("/")


@app.route("/api", defaults={"tool_id": ""}, methods=["GET", "POST"], strict_slashes=False)
@app.route("/api/<path:tool_id>", methods=["GET", "POST"], strict_slashes=False)
def proxy(tool_id):
    tool_id = (tool_id or "").strip("/")

    # Match /api/admin -> Admin Panel (support user's desired URL structure)
    if tool_id == "admin":
        if not session.get("admin"):
            return redirect("/api/admin/login")
        return Response(DASH_HTML, content_type="text/html")
    if tool_id == "admin/login":
        return admin_login()
    if tool_id == "admin/logout":
        return admin_logout()

    # Root /api -> API Directory & Live Maintenance Status Page (HTML for browser, JSON for API clients)
    if not tool_id:
        cat = build_catalog(include_reseller_price=False)
        wants_json = (
            request.args.get("format") == "json"
            or (
                "application/json" in (request.headers.get("Accept") or "")
                and "text/html" not in (request.headers.get("Accept") or "")
            )
        )
        if wants_json:
            return jsonify(
                ok=True,
                brand=cat["brand"],
                base_url=cat["api_base"],
                admin_url=cat["admin_url"],
                global_maintenance=cat["global_maintenance"],
                summary=cat["summary"],
                endpoints=[
                    {
                        "id": it["endpoint_id"],
                        "name": it["name"],
                        "category": it["category"],
                        "url": it["sample_url"],
                        "params": it["params"],
                        "status": it["state"],
                        "maintenance": it["maintenance"],
                        "available": it["available"],
                    }
                    for it in cat["items"]
                ],
                error_codes=[
                    {"code": e["code"], "tag": e["tag"], "title": e["title"], "meaning": e["meaning"]}
                    for e in ERROR_CODES
                ],
            )
        return Response(API_STATUS_HTML, content_type="text/html")

    # Actual API proxy execution
    t = TOOL_MAP.get(tool_id)
    if not t:
        return (
            jsonify(
                ok=False,
                error="Unknown endpoint",
                message=f"Endpoint '/api/{tool_id}' not found.",
                valid_endpoints=list(TOOL_MAP.keys()),
                docs_url=f"{_public_base()}/api",
                brand=BRAND,
            ),
            404,
        )
    if is_maintenance():
        return jsonify(ok=False, error="Service under maintenance", code=503, brand=BRAND), 503

    # FIX: Exact token match so 'pan' maintenance doesn't block 'panadv' / 'pantogstin'
    maint_hit, prod_name = is_tool_under_maintenance(tool_id)
    if maint_hit:
        return (
            jsonify(
                ok=False,
                error=f"API '{prod_name}' is under maintenance",
                code=503,
                brand=BRAND,
            ),
            503,
        )

    user_key = (request.args.get("key") or request.form.get("key") or "").strip()
    if not user_key:
        return _err_response(
            "missing", "🔑 Missing API Key",
            "Pass your key as a query parameter: ?key=YOUR_KEY",
            f"Get a key at {_public_base()} or @{TELEGRAM_CONTACT}", 401,
        )

    row, err = check_key(user_key, tool_id)
    if err:
        log_request(user_key, (row or {}).get("name", ""), tool_id, request.query_string.decode()[:300], "DENIED")
        return err

    params = {}
    for p in t["params"]:
        v = (request.args.get(p) or request.form.get(p) or "").strip()
        if not v:
            return jsonify(ok=False, error=f"Missing parameter '{p}'", code=400), 400
        params[p] = v

    if t["path"] == "__MUSIC__":
        try:
            up = requests.get(f"{MUSIC_API_BASE}/search", params={"song": params["song"]}, timeout=45)
        except requests.Timeout:
            log_request(user_key, row["name"], tool_id, str(params), "TIMEOUT")
            return jsonify(ok=False, error="Music API timeout", code=504), 504
        except Exception as e:
            log_request(user_key, row["name"], tool_id, str(params), "ERROR")
            return jsonify(ok=False, error=f"Music API error: {e}", code=502), 502
        try:
            data = up.json()
        except Exception:
            data = {"ok": True, "raw": up.text}
        if isinstance(data, dict):
            data["by"] = row.get("by_name") or BRAND
        db_write("UPDATE api_keys SET req_count = req_count + 1, last_used = ? WHERE id = ?", (iso(now_utc()), row["id"]))
        log_request(user_key, row["name"], tool_id, str(params), "OK")
        return jsonify(data), up.status_code

    payload = dict(params)
    payload["key"] = UPSTREAM_KEY
    try:
        up = requests.get(f"{UPSTREAM_BASE}/{t['path']}", params=payload, timeout=45)
        content = up.content
        ctype = up.headers.get("Content-Type", "application/json")
    except requests.Timeout:
        log_request(user_key, row["name"], tool_id, str(params), "TIMEOUT")
        return jsonify(ok=False, error="Upstream timeout", code=504), 504
    except Exception as e:
        log_request(user_key, row["name"], tool_id, str(params), "ERROR")
        return jsonify(ok=False, error=f"Upstream error: {e}", code=502), 502

    if "application/json" in ctype:
        try:
            data = up.json()
            if isinstance(data, dict):
                data.pop("by", None)
                data["by"] = row.get("by_name") or BRAND
                db_write("UPDATE api_keys SET req_count = req_count + 1, last_used = ? WHERE id = ?", (iso(now_utc()), row["id"]))
                log_request(user_key, row["name"], tool_id, str(params), "OK")
                return jsonify(data), up.status_code
        except Exception:
            pass

    db_write("UPDATE api_keys SET req_count = req_count + 1, last_used = ? WHERE id = ?", (iso(now_utc()), row["id"]))
    log_request(user_key, row["name"], tool_id, str(params), "OK")
    return Response(content, status=up.status_code, content_type=ctype)


# ============================================================
#              WEB STORE JSON APIs (/web/api/...)
# ============================================================
@app.route("/web/api/catalog")
def web_catalog():
    u = current_web_user()
    is_res = is_active_reseller(u)
    cat = build_catalog(include_reseller_price=True)
    cat["error_codes"] = ERROR_CODES
    cat["user"] = web_user_public(u)
    cat["is_reseller"] = is_res
    return jsonify(ok=True, **cat)


@app.route("/web/api/auth/register", methods=["POST"])
def web_register():
    d = request.get_json(silent=True) or {}
    username = (d.get("username") or "").strip().lower()
    email = (d.get("email") or "").strip()[:120]
    password = d.get("password") or ""
    if not re.fullmatch(r"[a-z0-9._-]{3,28}", username):
        return jsonify(ok=False, error="Username must be 3-28 chars (letters, numbers, . _ -)"), 400
    if len(password) < 6:
        return jsonify(ok=False, error="Password must be at least 6 characters"), 400
    if db_one("SELECT id FROM web_users WHERE username = ?", (username,)):
        return jsonify(ok=False, error="Username already taken"), 409
    uid = db_write(
        "INSERT INTO web_users(username,email,password_hash,wallet,reseller_status,created_at,last_active) "
        "VALUES (?,?,?,0,'none',?,?)",
        (username, email, generate_password_hash(password), iso(now_utc()), iso(now_utc())),
    )
    session["web_uid"] = uid
    u = db_one("SELECT * FROM web_users WHERE id = ?", (uid,))
    return jsonify(ok=True, user=web_user_public(u))


@app.route("/web/api/auth/login", methods=["POST"])
def web_login():
    d = request.get_json(silent=True) or {}
    username = (d.get("username") or "").strip().lower()
    password = d.get("password") or ""
    u = db_one("SELECT * FROM web_users WHERE username = ?", (username,))
    if not u or not check_password_hash(u["password_hash"], password):
        return jsonify(ok=False, error="Invalid username or password"), 401
    db_write("UPDATE web_users SET last_active = ? WHERE id = ?", (iso(now_utc()), u["id"]))
    session["web_uid"] = u["id"]
    return jsonify(ok=True, user=web_user_public(refresh_web_user_reseller_status(u)))


@app.route("/web/api/auth/logout", methods=["POST"])
def web_logout():
    session.pop("web_uid", None)
    return jsonify(ok=True)


@app.route("/web/api/me")
def web_me():
    u = current_web_user()
    if not u:
        return jsonify(ok=True, user=None)
    orders = db_fetch(
        "SELECT o.*, k.req_count, k.req_limit, k.by_name, k.status AS key_status, k.tools AS key_tools "
        "FROM orders o LEFT JOIN api_keys k ON k.key = o.api_key "
        "WHERE o.source='web' AND o.web_user_id=? ORDER BY o.id DESC LIMIT 50",
        (u["id"],),
    )
    txns = db_fetch(
        "SELECT id, amount, type, status, description, fampay_order_id, created_at "
        "FROM wallet_txns WHERE source='web' AND web_user_id=? ORDER BY id DESC LIMIT 30",
        (u["id"],),
    )
    base = _public_base()
    for o in orders:
        exp = parse_iso(o.get("expires_at"))
        o["expired"] = bool(exp and now_utc() >= exp)
        o["expires_human"] = humanize_expiry(exp)
        tool_ids = _parse_endpoint_list(o.get("key_tools"))
        urls = []
        for tid in tool_ids:
            tl = TOOL_MAP.get(tid)
            if tl:
                qs = "&".join(f"{pr}=YOUR_{pr.upper()}" for pr in tl["params"])
                urls.append(f"{base}/api/{tid}?key={o['api_key']}" + (f"&{qs}" if qs else ""))
        o["endpoint_urls"] = urls
    return jsonify(ok=True, user=web_user_public(u), orders=orders, txns=txns)


@app.route("/web/api/fund/create", methods=["POST"])
@web_login_required
def web_fund_create(u):
    d = request.get_json(silent=True) or {}
    try:
        amt = float(str(d.get("amount", "")).replace("₹", "").replace(",", "").strip())
    except Exception:
        return jsonify(ok=False, error="Enter a valid numeric amount"), 400
    if amt < 1:
        return jsonify(ok=False, error="Minimum deposit amount is ₹1"), 400
    if amt > 100000:
        return jsonify(ok=False, error="Maximum deposit amount is ₹100,000"), 400

    order_data = fampay_create_order(amt, f"web-{u['id']}", customer_name=u["username"])
    if "error" in order_data:
        return jsonify(ok=False, error=order_data["error"]), 502
    if "order_id" not in order_data:
        return jsonify(ok=False, error="Invalid response from FamPay gateway"), 502

    order_id = order_data["order_id"]
    db_write(
        "INSERT INTO wallet_txns(tg_id,amount,type,status,fampay_order_id,description,created_at,source,web_user_id) "
        "VALUES (0,?, 'add', 'pending', ?, ?, ?, 'web', ?)",
        (amt, order_id, f"Web wallet top-up ₹{amt:.2f}", iso(now_utc()), u["id"]),
    )
    return jsonify(
        ok=True,
        order_id=order_id,
        amount=amt,
        payable_amount=order_data.get("payable_amount", amt),
        qr_url=order_data.get("qr_url", ""),
        checkout_url=order_data.get("checkout_url", ""),
    )


@app.route("/web/api/fund/status/<order_id>")
@web_login_required
def web_fund_status(u, order_id):
    txn = db_one(
        "SELECT * FROM wallet_txns WHERE fampay_order_id=? AND source='web' AND web_user_id=?",
        (order_id, u["id"]),
    )
    if not txn:
        return jsonify(ok=False, error="Order not found"), 404
    res = settle_fampay_order(order_id)
    fresh = current_web_user()
    res["ok"] = True
    res["wallet"] = round(float(fresh["wallet"]), 2) if fresh else 0.0
    return jsonify(res)


@app.route("/web/api/buy", methods=["POST"])
@web_login_required
def web_buy(u):
    if is_maintenance():
        return jsonify(ok=False, error="Marketplace is currently under maintenance"), 503
    d = request.get_json(silent=True) or {}
    try:
        pid = int(d.get("product_id"))
    except Exception:
        return jsonify(ok=False, error="Invalid product"), 400
    plan = str(d.get("plan") or "").strip().lower()
    if plan not in PLAN_DAYS:
        return jsonify(ok=False, error="Invalid plan selected"), 400
    custom_name = (d.get("key_name") or "").strip()[:40] or u["username"]

    p = db_one("SELECT * FROM api_products WHERE id = ?", (pid,))
    if not p or p.get("status") != "active":
        return jsonify(ok=False, error="Product unavailable"), 404
    if p.get("maintenance"):
        return jsonify(ok=False, error=f"'{p['name']}' is currently under maintenance"), 503

    base_price = float(p.get(PLAN_COL[plan]) or 0)
    if base_price <= 0:
        return jsonify(ok=False, error="Selected plan is unavailable"), 400
    is_res = is_active_reseller(u)
    final_price = round(base_price * 0.5 if is_res else base_price, 2)

    key = "FT-" + secrets.token_hex(10).upper()
    days = PLAN_DAYS[plan]
    expires_at = iso(now_utc() + timedelta(days=days)) if plan != "lt" else None
    tools_val = p["endpoints"] if p.get("endpoints") else "all"

    c = _conn()
    try:
        cur = c.execute(
            "UPDATE web_users SET wallet = ROUND(wallet - ?, 2) WHERE id = ? AND wallet >= ?",
            (final_price, u["id"], final_price),
        )
        if cur.rowcount != 1:
            c.rollback()
            return jsonify(
                ok=False,
                error=f"Insufficient balance (Need ₹{final_price:.2f}, Have ₹{u['wallet']:.2f})",
                code="INSUFFICIENT_BALANCE",
            ), 400
        c.execute(
            "INSERT INTO wallet_txns(tg_id,amount,type,status,description,created_at,source,web_user_id) "
            "VALUES (0,?, 'deduct', 'success', ?, ?, 'web', ?)",
            (final_price, f"Purchase: {p['name']} ({PLAN_LABEL[plan]})", iso(now_utc()), u["id"]),
        )
        c.execute(
            "INSERT INTO api_keys(key,name,by_name,tools,created_at,expires_at,req_limit,req_count,status,price,note) "
            "VALUES (?,?,?,?,?,?,5000,0,'active',?,?)",
            (
                key, custom_name, custom_name, tools_val,
                iso(now_utc()), expires_at, final_price,
                f"Web order · {p['name']} ({PLAN_LABEL[plan]}) · user {u['username']}",
            ),
        )
        cur_ord = c.execute(
            "INSERT INTO orders(tg_id,product_id,product_name,plan,amount,api_key,expires_at,status,created_at,source,web_user_id) "
            "VALUES (0,?,?,?,?,?,?, 'active', ?, 'web', ?)",
            (pid, p["name"], plan, final_price, key, expires_at, iso(now_utc()), u["id"]),
        )
        oid = cur_ord.lastrowid
        row = c.execute("SELECT wallet FROM web_users WHERE id = ?", (u["id"],)).fetchone()
        new_bal = float(row[0]) if row else 0.0
        c.commit()
    finally:
        c.close()

    notify_channel(u["username"], f"web:{u['id']}", p["name"], final_price, new_bal, key, "web")

    return jsonify(
        ok=True,
        order={
            "id": oid,
            "product_name": p["name"],
            "plan": plan,
            "plan_label": PLAN_LABEL[plan],
            "amount": final_price,
            "api_key": key,
            "by_name": custom_name,
            "expires_at": expires_at,
            "req_limit": 5000,
            "endpoint_urls": format_endpoints(p),
            "reseller_discount": is_res,
        },
        wallet=new_bal,
    )


@app.route("/web/api/orders/<int:oid>/toggle", methods=["POST"])
@web_login_required
def web_order_toggle(u, oid):
    o = db_one("SELECT * FROM orders WHERE id=? AND source='web' AND web_user_id=?", (oid, u["id"]))
    if not o:
        return jsonify(ok=False, error="Order not found"), 404
    exp = parse_iso(o.get("expires_at"))
    if exp and now_utc() >= exp:
        return jsonify(ok=False, error="Cannot toggle an expired key"), 400
    new_ord_status = "stopped" if o["status"] == "active" else "active"
    new_key_status = "suspended" if new_ord_status == "stopped" else "active"
    db_write("UPDATE orders SET status=? WHERE id=?", (new_ord_status, oid))
    db_write("UPDATE api_keys SET status=? WHERE key=?", (new_key_status, o["api_key"]))
    return jsonify(ok=True, status=new_ord_status)


@app.route("/web/api/reseller/upgrade", methods=["POST"])
@web_login_required
def web_reseller_upgrade(u):
    if is_active_reseller(u):
        return jsonify(ok=False, error="Reseller plan is already active"), 400
    price = float(get_setting("reseller_price", "149") or 149)
    expires_at = iso(now_utc() + timedelta(days=30))
    c = _conn()
    try:
        cur = c.execute(
            "UPDATE web_users SET wallet=ROUND(wallet-?,2), reseller_status='approved', reseller_expires_at=? "
            "WHERE id=? AND wallet>=?",
            (price, expires_at, u["id"], price),
        )
        if cur.rowcount != 1:
            c.rollback()
            return jsonify(ok=False, error=f"Insufficient balance (Need ₹{price:.0f})", code="INSUFFICIENT_BALANCE"), 400
        c.execute(
            "INSERT INTO wallet_txns(tg_id,amount,type,status,description,created_at,source,web_user_id) "
            "VALUES (0,?, 'deduct', 'success', 'Web Reseller upgrade (30 days)', ?, 'web', ?)",
            (price, iso(now_utc()), u["id"]),
        )
        c.commit()
    finally:
        c.close()
    fresh = current_web_user()
    return jsonify(ok=True, user=web_user_public(fresh))


# ============================================================
#              HEALTH & ERROR HANDLERS
# ============================================================
@app.errorhandler(404)
def handle_404(e):
    if request.path.startswith("/api") or request.path.startswith("/web/api"):
        return jsonify(ok=False, error="Endpoint not found", code=404, path=request.path, brand=BRAND), 404
    return e


@app.errorhandler(500)
def handle_500(e):
    if request.path.startswith("/api") or request.path.startswith("/web/api"):
        return jsonify(ok=False, error="Internal server error", code=500, brand=BRAND), 500
    return e


@app.route("/health")
def health():
    cat = build_catalog()
    return jsonify(
        ok=True,
        brand=BRAND,
        time=iso(now_utc()),
        db=DB_PATH,
        telegram=bool(get_bot_token()),
        bot_running=TG_POLL_RUNNING,
        bot_username=TG_BOT_INFO.get("username", ""),
        bot_mode=TG_BOT_INFO.get("mode", "stopped"),
        bot_error=TG_BOT_INFO.get("last_error", ""),
        contact=TELEGRAM_CONTACT,
        upstream=UPSTREAM_BASE,
        tools=len(TOOLS),
        online_tools=cat["summary"]["operational"],
        maintenance_tools=cat["summary"]["maintenance"],
        maintenance=is_maintenance(),
    )


# ============================================================
#              ADMIN ROUTES (/admin & /api/admin)
# ============================================================
@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        wants_json = request.is_json or "application/json" in (request.headers.get("Accept") or "")
        data = request.get_json(silent=True) or request.form
        u = (data.get("username") or "").strip()
        p = (data.get("password") or "").strip()
        ok_admin = u == ADMIN_USER and p == ADMIN_PASS
        ok_member = False
        member_row = None
        if not ok_admin:
            member_row = db_one("SELECT * FROM members WHERE username = ? AND status = 'active'", (u,))
            if member_row and check_password_hash(member_row["password_hash"], p):
                mexp = parse_iso(member_row.get("expires_at"))
                if mexp and now_utc() >= mexp:
                    if wants_json:
                        return jsonify(ok=False, error="Member login expired"), 401
                    return Response(
                        LOGIN_HTML.replace("__ERR__", "Member login expired").replace("__ERR_STYLE__", "display:block"),
                        401, content_type="text/html",
                    )
                ok_member = True
        if ok_admin or ok_member:
            session["admin"] = True
            session["username"] = u
            if ok_admin:
                session["role"] = "admin"
                session["name"] = u
            else:
                session["role"] = "member"
                session["name"] = member_row.get("name") or u
                db_write("UPDATE members SET last_login = ? WHERE id = ?", (iso(now_utc()), member_row["id"]))
            if wants_json:
                return jsonify(ok=True, role=session["role"])
            return redirect("/admin")
        if wants_json:
            return jsonify(ok=False, error="Invalid username or password"), 401
        return Response(
            LOGIN_HTML.replace("__ERR__", "Invalid username or password").replace("__ERR_STYLE__", "display:block"),
            401, content_type="text/html",
        )
    return Response(
        LOGIN_HTML.replace("__ERR__", "").replace("__ERR_STYLE__", "display:none"),
        content_type="text/html",
    )


@app.route("/admin/logout")
def admin_logout():
    session.pop("admin", None)
    session.pop("username", None)
    session.pop("role", None)
    session.pop("name", None)
    return redirect("/admin/login")


@app.route("/admin")
@admin_required
def admin_home():
    return Response(DASH_HTML, content_type="text/html")


# ============================================================
#              ADMIN JSON APIs
# ============================================================
@app.route("/admin/api/me")
@admin_required
def api_me():
    return jsonify(ok=True, username=session.get("username"), role=session.get("role"), name=session.get("name"))


@app.route("/admin/api/tools")
@admin_required
def api_tools():
    return jsonify(ok=True, tools=TOOLS)


@app.route("/admin/api/stats")
@admin_required
def api_stats():
    keys = [key_state(k) for k in db_fetch("SELECT * FROM api_keys")]
    total_keys = len(keys)
    active_keys = sum(1 for k in keys if k["status"] == "active" and not k["expired"])
    suspended = sum(1 for k in keys if k["status"] != "active")
    expired = sum(1 for k in keys if k["expired"])
    total_requests = sum(int(k["req_count"] or 0) for k in keys)
    today = now_utc().date().isoformat()
    today_requests = db_one("SELECT COUNT(*) c FROM logs WHERE substr(ts,1,10)=?", (today,))["c"]
    tg_users = db_one("SELECT COUNT(*) c FROM users")["c"]
    web_users = db_one("SELECT COUNT(*) c FROM web_users")["c"]
    total_orders = db_one("SELECT COUNT(*) c FROM orders")["c"]
    total_resellers = (
        db_one("SELECT COUNT(*) c FROM users WHERE reseller_status='approved'")["c"]
        + db_one("SELECT COUNT(*) c FROM web_users WHERE reseller_status='approved'")["c"]
    )
    pending_resellers = db_one("SELECT COUNT(*) c FROM users WHERE reseller_status='pending'")["c"]
    total_wallet_deposit = db_one("SELECT COALESCE(SUM(amount),0) s FROM wallet_txns WHERE type='add' AND status='success'")["s"]
    total_revenue_orders = db_one("SELECT COALESCE(SUM(amount),0) s FROM orders")["s"]
    today_orders = db_one("SELECT COUNT(*) c FROM orders WHERE substr(created_at,1,10)=?", (today,))["c"]
    today_revenue = db_one("SELECT COALESCE(SUM(amount),0) s FROM orders WHERE substr(created_at,1,10)=?", (today,))["s"]
    return jsonify(
        ok=True,
        total_keys=total_keys,
        active_keys=active_keys,
        suspended_keys=suspended,
        expired_keys=expired,
        total_requests=total_requests,
        today_requests=today_requests,
        total_users=tg_users + web_users,
        tg_users=tg_users,
        web_users=web_users,
        total_orders=total_orders,
        total_resellers=total_resellers,
        pending_resellers=pending_resellers,
        total_wallet_deposit=total_wallet_deposit,
        total_revenue=total_revenue_orders,
        today_orders=today_orders,
        today_revenue=today_revenue,
        maintenance=is_maintenance(),
    )


@app.route("/admin/api/keys", methods=["GET"])
@admin_required
def api_keys_list():
    q = (request.args.get("q") or "").strip().lower()
    rows = [key_state(r) for r in db_fetch("SELECT * FROM api_keys ORDER BY id DESC")]
    if q:
        rows = [
            r for r in rows
            if q in (r["key"] or "").lower()
            or q in (r["name"] or "").lower()
            or q in (r["tools"] or "").lower()
        ]
    return jsonify(ok=True, keys=rows, total_tools=TOTAL_TOOLS)


@app.route("/admin/api/keys", methods=["POST"])
@admin_required
def api_keys_create():
    d = request.get_json(silent=True) or {}
    key = (d.get("key") or "").strip() or ("FT-" + secrets.token_hex(10).upper())
    if db_one("SELECT id FROM api_keys WHERE key = ?", (key,)):
        return jsonify(ok=False, error="This key exists"), 409
    name = (d.get("name") or "").strip()[:60] or "unnamed"
    by_name = (d.get("by_name") or "").strip()[:60] or BRAND
    tools = d.get("tools") or ["all"]
    if isinstance(tools, str):
        tools = [x.strip() for x in tools.split(",") if x.strip()]
    tools = [t for t in tools if t in TOOL_MAP]
    if not tools or "all" in tools or len(set(tools)) >= TOTAL_TOOLS:
        tools_str = "all"
    else:
        tools_str = ",".join(sorted(set(tools)))
    expires_ms = d.get("expires_ms")
    expires_at = ms_to_iso(expires_ms) if expires_ms else None
    try:
        req_limit = max(0, int(d.get("req_limit") or 0))
    except Exception:
        req_limit = 0
    try:
        price = max(0.0, float(d.get("price") or 0))
    except Exception:
        price = 0.0
    note = (d.get("note") or "").strip()[:300]
    kid = db_write(
        "INSERT INTO api_keys(key,name,by_name,tools,created_at,expires_at,req_limit,req_count,status,price,note) "
        "VALUES (?,?,?,?,?,?,?,0,'active',?,?)",
        (key, name, by_name, tools_str, iso(now_utc()), expires_at, req_limit, price, note),
    )
    return jsonify(ok=True, key=key_state(db_one("SELECT * FROM api_keys WHERE id = ?", (kid,))))


@app.route("/admin/api/keys/<int:kid>", methods=["PATCH"])
@admin_required
def api_keys_edit(kid):
    if not db_one("SELECT * FROM api_keys WHERE id = ?", (kid,)):
        return jsonify(ok=False, error="Not found"), 404
    d = request.get_json(silent=True) or {}
    updates = {}
    if "name" in d:
        updates["name"] = (d.get("name") or "").strip()[:60] or "unnamed"
    if "by_name" in d:
        updates["by_name"] = (d.get("by_name") or "").strip()[:60]
    if "tools" in d:
        tools = d.get("tools") or ["all"]
        if isinstance(tools, str):
            tools = [x.strip() for x in tools.split(",") if x.strip()]
        tools = [t for t in tools if t in TOOL_MAP]
        if not tools or "all" in tools or len(set(tools)) >= TOTAL_TOOLS:
            updates["tools"] = "all"
        else:
            updates["tools"] = ",".join(sorted(set(tools)))
    if "req_limit" in d:
        try:
            updates["req_limit"] = max(0, int(d.get("req_limit") or 0))
        except Exception:
            updates["req_limit"] = 0
    if "expires_ms" in d:
        updates["expires_at"] = ms_to_iso(d.get("expires_ms")) if d.get("expires_ms") else None
    if "price" in d:
        try:
            updates["price"] = max(0.0, float(d.get("price") or 0))
        except Exception:
            updates["price"] = 0.0
    if "note" in d:
        updates["note"] = (d.get("note") or "").strip()[:300]
    if "status" in d and d["status"] in ("active", "suspended"):
        updates["status"] = d["status"]
    if updates:
        sets = ", ".join(f"{k}=?" for k in updates)
        db_write(f"UPDATE api_keys SET {sets} WHERE id=?", tuple(updates.values()) + (kid,))
    return jsonify(ok=True, key=key_state(db_one("SELECT * FROM api_keys WHERE id = ?", (kid,))))


@app.route("/admin/api/keys/<int:kid>/reset", methods=["POST"])
@admin_required
def api_keys_reset(kid):
    db_write("UPDATE api_keys SET req_count = 0 WHERE id = ?", (kid,))
    return jsonify(ok=True)


@app.route("/admin/api/keys/<int:kid>", methods=["DELETE"])
@admin_required
def api_keys_delete(kid):
    db_write("DELETE FROM api_keys WHERE id = ?", (kid,))
    return jsonify(ok=True)


@app.route("/admin/api/logs")
@admin_required
def api_logs():
    q = (request.args.get("q") or "").strip()
    try:
        limit = min(1000, max(1, int(request.args.get("limit") or 200)))
    except Exception:
        limit = 200
    sql = "SELECT * FROM logs WHERE 1=1"
    args = []
    if q:
        sql += " AND (key LIKE ? OR name LIKE ? OR tool LIKE ? OR query LIKE ?)"
        like = f"%{q}%"
        args += [like] * 4
    sql += " ORDER BY id DESC LIMIT ?"
    args.append(limit)
    return jsonify(ok=True, logs=db_fetch(sql, tuple(args)))


@app.route("/admin/api/products", methods=["GET"])
@admin_required
def api_products_list():
    products = db_fetch("SELECT * FROM api_products ORDER BY id")
    for p in products:
        p["emoji"] = _tool_emoji_from_endpoint(p.get("endpoints"))
    return jsonify(ok=True, products=products)


@app.route("/admin/api/products/apply-default-prices", methods=["POST"])
@admin_required
def api_products_apply_default_prices():
    n = apply_default_prices(force=True)
    return jsonify(ok=True, updated=n)


@app.route("/admin/api/products", methods=["POST"])
@admin_required
def api_products_create():
    d = request.get_json(silent=True) or {}
    name = (d.get("name") or "").strip()
    if not name:
        return jsonify(ok=False, error="Name required"), 400
    pid = db_write(
        "INSERT INTO api_products(name,description,endpoints,price_1d,price_1w,price_1m,price_3m,price_lt,status,maintenance,created_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (
            name[:80], (d.get("description") or "")[:500],
            (d.get("endpoints") or "all")[:200],
            float(d.get("price_1d") or 0), float(d.get("price_1w") or 0),
            float(d.get("price_1m") or 0), float(d.get("price_3m") or 0),
            float(d.get("price_lt") or 0), "active", 0, iso(now_utc()),
        ),
    )
    return jsonify(ok=True, product=db_one("SELECT * FROM api_products WHERE id=?", (pid,)))


@app.route("/admin/api/products/<int:pid>", methods=["PATCH"])
@admin_required
def api_products_edit(pid):
    d = request.get_json(silent=True) or {}
    updates = {}
    for k in ("name", "description", "endpoints", "status"):
        if k in d:
            updates[k] = str(d[k])[:500]
    if "maintenance" in d:
        updates["maintenance"] = 1 if d["maintenance"] else 0
    for k in ("price_1d", "price_1w", "price_1m", "price_3m", "price_lt"):
        if k in d:
            try:
                updates[k] = float(d[k] or 0)
            except Exception:
                updates[k] = 0.0
    if updates:
        sets = ", ".join(f"{k}=?" for k in updates)
        db_write(f"UPDATE api_products SET {sets} WHERE id=?", tuple(updates.values()) + (pid,))
    return jsonify(ok=True, product=db_one("SELECT * FROM api_products WHERE id=?", (pid,)))


@app.route("/admin/api/products/<int:pid>", methods=["DELETE"])
@admin_required
def api_products_delete(pid):
    db_write("DELETE FROM api_products WHERE id=?", (pid,))
    return jsonify(ok=True)


@app.route("/admin/api/users", methods=["GET"])
@admin_required
def api_users_list():
    q = (request.args.get("q") or "").strip().lower()
    tg_rows = db_fetch("SELECT * FROM users ORDER BY id DESC LIMIT 500")
    for r in tg_rows:
        refresh_user_reseller_status(r)
        r["reseller_active"] = is_active_reseller(r)
        r["source"] = "telegram"
        r["account_id"] = r["tg_id"]
    web_rows = db_fetch("SELECT id, username, email, wallet, reseller_status, reseller_expires_at, created_at, last_active FROM web_users ORDER BY id DESC LIMIT 500")
    for w in web_rows:
        refresh_web_user_reseller_status(w)
        w["reseller_active"] = is_active_reseller(w)
        w["source"] = "web"
        w["tg_id"] = w["id"]
        w["account_id"] = w["id"]
        w["first_name"] = w.get("email") or "Web Customer"
    combined = web_rows + tg_rows
    if q:
        combined = [
            r for r in combined
            if q in str(r.get("account_id", ""))
            or q in (r.get("username") or "").lower()
            or q in (r.get("first_name") or "").lower()
            or q in (r.get("source") or "").lower()
        ]
    return jsonify(ok=True, users=combined)


@app.route("/admin/api/users/fund", methods=["POST"])
@admin_required
def api_users_fund():
    d = request.get_json(silent=True) or {}
    source = d.get("source", "telegram")
    try:
        uid = int(d.get("tg_id"))
    except Exception:
        return jsonify(ok=False, error="Invalid user ID"), 400
    try:
        amount = float(d.get("amount") or 0)
    except Exception:
        return jsonify(ok=False, error="Invalid amount"), 400
    action = d.get("action", "add")
    if amount <= 0:
        return jsonify(ok=False, error="Amount must be > 0"), 400

    if source == "web":
        u = db_one("SELECT * FROM web_users WHERE id=?", (uid,))
        if not u:
            return jsonify(ok=False, error="Web user not found"), 404
        new_bal = round(u["wallet"] + amount, 2) if action == "add" else round(max(0, u["wallet"] - amount), 2)
        db_write("UPDATE web_users SET wallet=? WHERE id=?", (new_bal, uid))
        db_write(
            "INSERT INTO wallet_txns(tg_id,amount,type,status,description,created_at,source,web_user_id) "
            "VALUES (0,?,?, 'success', ?, ?, 'web', ?)",
            (amount, "add" if action == "add" else "deduct", f"Admin manual {action}", iso(now_utc()), uid),
        )
        return jsonify(ok=True, wallet=new_bal)

    u = db_one("SELECT * FROM users WHERE tg_id=?", (uid,))
    if not u:
        return jsonify(ok=False, error="User not found"), 404
    new_bal = round(u["wallet"] + amount, 2) if action == "add" else round(max(0, u["wallet"] - amount), 2)
    db_write("UPDATE users SET wallet=? WHERE tg_id=?", (new_bal, uid))
    db_write(
        "INSERT INTO wallet_txns(tg_id,amount,type,status,description,created_at,source) VALUES (?,?,?, 'success', ?, ?, 'telegram')",
        (uid, amount, "add" if action == "add" else "deduct", f"Admin manual {action}", iso(now_utc())),
    )
    try:
        emoji = "📥" if action == "add" else "📤"
        _tg_send(u["tg_id"], f"{emoji} <b>Wallet Updated by Admin</b>\n\nAmount: <b>₹{amount:.2f}</b>\nBalance: <b>₹{new_bal:.2f}</b>")
    except Exception:
        pass
    return jsonify(ok=True, wallet=new_bal)


@app.route("/admin/api/orders", methods=["GET"])
@admin_required
def api_orders_list():
    q = (request.args.get("q") or "").strip().lower()
    rows = db_fetch(
        "SELECT o.*, u.username AS tg_username, w.username AS web_username "
        "FROM orders o "
        "LEFT JOIN users u ON o.source != 'web' AND u.tg_id = o.tg_id "
        "LEFT JOIN web_users w ON o.source = 'web' AND w.id = o.web_user_id "
        "ORDER BY o.id DESC LIMIT 300"
    )
    for r in rows:
        r["username"] = r.get("web_username") if r.get("source") == "web" else r.get("tg_username")
    if q:
        rows = [
            r for r in rows
            if q in (r["product_name"] or "").lower()
            or q in (r["api_key"] or "").lower()
            or q in str(r["tg_id"])
            or q in (r["username"] or "").lower()
        ]
    return jsonify(ok=True, orders=rows)


@app.route("/admin/api/resellers", methods=["GET"])
@admin_required
def api_resellers_list():
    tg_rows = db_fetch("SELECT * FROM users WHERE reseller_status='approved' OR reseller_status='pending' ORDER BY id DESC")
    for r in tg_rows:
        refresh_user_reseller_status(r)
        r["reseller_active"] = is_active_reseller(r)
        r["source"] = "telegram"
        r["account_id"] = r["tg_id"]
    web_rows = db_fetch(
        "SELECT id, username, wallet, reseller_status, reseller_expires_at, created_at "
        "FROM web_users WHERE reseller_status='approved' ORDER BY id DESC"
    )
    for w in web_rows:
        refresh_web_user_reseller_status(w)
        w["reseller_active"] = is_active_reseller(w)
        w["source"] = "web"
        w["tg_id"] = w["id"]
        w["account_id"] = w["id"]
    return jsonify(ok=True, resellers=web_rows + tg_rows)


@app.route("/admin/api/resellers/<int:uid>/remove", methods=["POST"])
@admin_required
def api_reseller_remove(uid):
    d = request.get_json(silent=True) or {}
    if d.get("source") == "web":
        db_write("UPDATE web_users SET reseller_status='none', reseller_expires_at=NULL WHERE id=?", (uid,))
        return jsonify(ok=True)
    db_write("UPDATE users SET reseller_status='none', reseller_expires_at=NULL WHERE tg_id=?", (uid,))
    try:
        _tg_send(uid, "⚠️ <b>Your Reseller Status has been removed by Admin.</b>")
    except Exception:
        pass
    return jsonify(ok=True)


@app.route("/admin/api/tutorials", methods=["GET"])
@admin_required
def api_tutorials_list():
    return jsonify(ok=True, tutorials=db_fetch("SELECT * FROM tutorials ORDER BY id DESC"))


@app.route("/admin/api/tutorials/<int:tid>", methods=["DELETE"])
@admin_required
def api_tutorial_delete(tid):
    db_write("DELETE FROM tutorials WHERE id=?", (tid,))
    return jsonify(ok=True)


@app.route("/admin/api/broadcast", methods=["POST"])
@admin_required
def api_broadcast():
    d = request.get_json(silent=True) or {}
    text = (d.get("text") or "").strip()
    if not text:
        return jsonify(ok=False, error="Text required"), 400
    users = db_fetch("SELECT tg_id FROM users")
    sent = 0
    failed = 0
    for u in users:
        try:
            r = _tg_send(u["tg_id"], text)
            if r and r.get("ok"):
                sent += 1
            else:
                failed += 1
        except Exception:
            failed += 1
        time.sleep(0.05)
    return jsonify(ok=True, sent=sent, failed=failed)


@app.route("/admin/api/telegram/config", methods=["GET"])
@super_admin_required
def api_tg_config():
    return jsonify(
        ok=True,
        token=get_bot_token(),
        chat_id=get_bot_chat(),
        secret=get_bot_secret(),
        public_url=get_public_url() or _public_base(),
        channel_id=get_channel_id(),
        support_username=get_support_username(),
        fampay_key_set=bool(get_fampay_key()),
        maintenance=is_maintenance(),
        reseller_price=get_setting("reseller_price", "149"),
        bot_running=TG_POLL_RUNNING,
        bot_info=TG_BOT_INFO,
    )


@app.route("/admin/api/telegram/save-token", methods=["POST"])
@super_admin_required
def api_tg_save_token():
    d = request.get_json(silent=True) or {}
    token = (d.get("token") or "").strip()
    if not token:
        return jsonify(ok=False, error="Empty"), 400
    try:
        r = requests.get(f"https://api.telegram.org/bot{token}/getMe", timeout=15)
        res = r.json()
        if not res.get("ok"):
            return jsonify(ok=False, error=res.get("description", "Invalid token")), 400
        bot_username = (res.get("result") or {}).get("username", "")
    except Exception as e:
        return jsonify(ok=False, error=f"Verify failed: {e}"), 500
    set_setting("tg_bot_token", token)
    try:
        requests.post(f"https://api.telegram.org/bot{token}/deleteWebhook", json={}, timeout=10)
    except Exception:
        pass
    start_bot_thread(force_restart=True)
    return jsonify(ok=True, bot_username=bot_username, bot_running=TG_POLL_RUNNING)


@app.route("/admin/api/telegram/save-chat", methods=["POST"])
@super_admin_required
def api_tg_save_chat():
    d = request.get_json(silent=True) or {}
    set_setting("tg_chat_id", str(d.get("chat_id") or "").strip())
    return jsonify(ok=True)


@app.route("/admin/api/telegram/save-channel", methods=["POST"])
@super_admin_required
def api_tg_save_channel():
    d = request.get_json(silent=True) or {}
    set_setting("tg_channel_id", str(d.get("channel_id") or "").strip())
    return jsonify(ok=True)


@app.route("/admin/api/telegram/save-support", methods=["POST"])
@super_admin_required
def api_tg_save_support():
    d = request.get_json(silent=True) or {}
    set_setting("support_username", (d.get("support_username") or "").strip().lstrip("@"))
    return jsonify(ok=True)


@app.route("/admin/api/telegram/save-fampay", methods=["POST"])
@super_admin_required
def api_tg_save_fampay():
    d = request.get_json(silent=True) or {}
    key = (d.get("api_key") or "").strip()
    if key:
        set_setting("fampay_api_key", key)
    return jsonify(ok=True, fampay_key_set=bool(get_fampay_key()))


@app.route("/admin/api/telegram/save-reseller-price", methods=["POST"])
@super_admin_required
def api_tg_save_reseller_price():
    d = request.get_json(silent=True) or {}
    try:
        price = float(d.get("price") or 149)
    except Exception:
        price = 149
    set_setting("reseller_price", str(price))
    return jsonify(ok=True, price=price)


@app.route("/admin/api/telegram/maintenance", methods=["POST"])
@super_admin_required
def api_tg_maintenance():
    d = request.get_json(silent=True) or {}
    val = "1" if d.get("enabled") else "0"
    set_setting("maintenance_mode", val)
    return jsonify(ok=True, maintenance=(val == "1"))


@app.route("/admin/api/telegram/install", methods=["POST"])
@super_admin_required
def api_tg_install():
    token = get_bot_token()
    if not token:
        return jsonify(ok=False, error="Save bot token first"), 400
    try:
        requests.post(f"https://api.telegram.org/bot{token}/deleteWebhook", json={"drop_pending_updates": False}, timeout=10)
    except Exception:
        pass
    start_bot_thread(force_restart=True)
    test_ok = False
    if get_bot_chat():
        res = _tg_send(get_bot_chat(), "✅ <b>Bot is LIVE!</b>\n\n💡 Send /start or /admin to begin.")
        test_ok = bool(res and res.get("ok"))
    return jsonify(ok=True, polling=True, test_sent=test_ok, running=TG_POLL_RUNNING, bot_info=TG_BOT_INFO)


@app.route("/admin/api/telegram/status", methods=["GET"])
@super_admin_required
def api_tg_status():
    token = get_bot_token()
    if not token:
        return jsonify(ok=True, configured=False, running=False, bot_info=TG_BOT_INFO)
    try:
        r = requests.get(f"https://api.telegram.org/bot{token}/getWebhookInfo", timeout=15)
        return jsonify(ok=True, configured=True, info=r.json(), running=TG_POLL_RUNNING, bot_info=TG_BOT_INFO)
    except Exception as e:
        return jsonify(ok=False, error=str(e), running=TG_POLL_RUNNING, bot_info=TG_BOT_INFO), 500


@app.route("/admin/api/telegram/test", methods=["POST"])
@super_admin_required
def api_tg_test():
    chat_id = get_bot_chat()
    if not chat_id:
        return jsonify(ok=False, error="Save Chat ID first"), 400
    res = _tg_send(chat_id, "🧪 <b>Test</b> — Bot connected. Send /admin to open admin panel.")
    if res and res.get("ok"):
        return jsonify(ok=True)
    return jsonify(ok=False, error=(res or {}).get("description", "Failed")), 400


@app.route("/admin/api/settings/public-url", methods=["POST"])
@super_admin_required
def api_save_public_url():
    d = request.get_json(silent=True) or {}
    set_setting("public_base_url", (d.get("url") or "").strip().rstrip("/"))
    return jsonify(ok=True)


# ============================================================
#              HTML 1: PUBLIC STOREFRONT (/)
# ============================================================
STORE_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SHAYAN_EXPLORER · API Marketplace</title>
<meta name="description" content="SHAYAN_EXPLORER API Marketplace — browse live APIs, monitor real-time maintenance status, add funds via UPI, generate API keys instantly, and inspect full error code documentation.">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600&family=Plus+Jakarta+Sans:wght@600;700;800&display=swap" rel="stylesheet">
<style>
:root {
  --bg: #070a0f;
  --surface: #0e141f;
  --surface-2: #141c2b;
  --surface-hover: #182234;
  --border: rgba(148, 163, 184, 0.14);
  --border-strong: rgba(56, 189, 248, 0.32);
  --text: #f1f5f9;
  --text-soft: #cbd5e1;
  --muted: #8494aa;
  --accent: #0ea5e9;
  --accent-bright: #38bdf8;
  --accent-ink: #041524;
  --ok: #10b981;
  --ok-bg: rgba(16, 185, 129, 0.12);
  --warn: #f59e0b;
  --warn-bg: rgba(245, 158, 11, 0.12);
  --err: #f43f5e;
  --err-bg: rgba(244, 63, 94, 0.12);
  --radius: 14px;
  --radius-sm: 10px;
  --maxw: 1240px;
}

* { box-sizing: border-box; margin: 0; padding: 0; }
html { scroll-behavior: smooth; }
body {
  font-family: 'Inter', system-ui, -apple-system, sans-serif;
  background: var(--bg);
  color: var(--text);
  line-height: 1.55;
  overflow-x: hidden;
  min-height: 100vh;
}
body::before {
  content: "";
  position: fixed;
  inset: 0;
  pointer-events: none;
  z-index: 0;
  background: radial-gradient(950px 460px at 50% -120px, rgba(14, 165, 233, 0.12), transparent 65%);
}

a { color: inherit; text-decoration: none; }
button, input, select { font-family: inherit; }
.mono { font-family: 'JetBrains Mono', ui-monospace, monospace; }
.wrap { position: relative; z-index: 1; max-width: var(--maxw); margin: 0 auto; padding: 0 24px; }

/* Navigation */
.nav {
  position: sticky; top: 0; z-index: 80;
  background: rgba(7, 10, 15, 0.86);
  backdrop-filter: blur(16px);
  border-bottom: 1px solid var(--border);
}
.nav-inner {
  max-width: var(--maxw); margin: 0 auto; padding: 14px 24px;
  display: flex; align-items: center; gap: 20px;
}
.brand { display: flex; align-items: center; gap: 11px; flex-shrink: 0; }
.brand-mark {
  width: 34px; height: 34px; border-radius: 9px;
  background: var(--accent); color: var(--accent-ink);
  display: grid; place-items: center;
  font-family: 'Plus Jakarta Sans', sans-serif; font-weight: 800; font-size: 13px; letter-spacing: 0.5px;
}
.brand-name {
  font-family: 'Plus Jakarta Sans', sans-serif;
  font-weight: 800; font-size: 14.5px; letter-spacing: 0.8px; color: var(--text);
}
.nav-links { display: flex; align-items: center; gap: 4px; margin-left: 8px; }
.nav-links a {
  padding: 7px 12px; border-radius: 8px; font-size: 13.5px; font-weight: 500;
  color: var(--muted); transition: color .18s, background .18s;
}
.nav-links a:hover { color: var(--text); background: rgba(148, 163, 184, 0.08); }
.nav-spacer { flex: 1; }
.nav-actions { display: flex; align-items: center; gap: 8px; }

.mobile-toggle {
  display: none; background: transparent; border: 1px solid var(--border);
  color: var(--text); width: 38px; height: 38px; border-radius: 9px;
  cursor: pointer; font-size: 18px; align-items: center; justify-content: center;
}

/* Buttons */
.btn {
  display: inline-flex; align-items: center; justify-content: center; gap: 7px;
  padding: 9px 16px; border-radius: var(--radius-sm);
  font-size: 13.5px; font-weight: 600; cursor: pointer;
  border: 1px solid transparent; transition: transform .15s, background .18s, border-color .18s, opacity .18s;
  white-space: nowrap;
}
.btn:active { transform: translateY(1px); }
.btn:disabled { opacity: 0.45; cursor: not-allowed; }
.btn-primary { background: var(--accent); color: var(--accent-ink); }
.btn-primary:hover:not(:disabled) { background: var(--accent-bright); }
.btn-ghost {
  background: transparent; color: var(--text-soft); border-color: var(--border);
}
.btn-ghost:hover:not(:disabled) { border-color: rgba(148, 163, 184, 0.34); color: var(--text); background: rgba(148,163,184,0.06); }
.btn-soft {
  background: rgba(14, 165, 233, 0.12); color: var(--accent-bright);
}
.btn-soft:hover:not(:disabled) { background: rgba(14, 165, 233, 0.2); }
.btn-danger { background: var(--err-bg); color: #fda4af; }
.btn-danger:hover:not(:disabled) { background: rgba(244, 63, 94, 0.22); }
.btn-ok { background: var(--ok-bg); color: #6ee7b7; }
.btn-sm { padding: 6px 11px; font-size: 12px; border-radius: 8px; }
.btn-lg { padding: 12px 22px; font-size: 14.5px; border-radius: 11px; }

.wallet-pill {
  display: inline-flex; align-items: center; gap: 7px;
  padding: 7px 12px; border-radius: 999px;
  background: var(--surface-2); border: 1px solid var(--border);
  font-size: 13px; font-weight: 600; color: var(--text); cursor: pointer;
}
.wallet-pill strong { color: #6ee7b7; font-family: 'JetBrains Mono', monospace; font-weight: 600; }

/* Global Maintenance Banner */
.maint-banner {
  display: none; background: var(--warn-bg); border-bottom: 1px solid rgba(245, 158, 11, 0.32);
  color: #fde68a; font-size: 13px; font-weight: 600; padding: 11px 24px; text-align: center;
}
.maint-banner.show { display: block; }

/* Hero */
.hero {
  padding: 68px 0 44px;
  display: grid; grid-template-columns: 1.25fr 0.75fr; gap: 40px; align-items: center;
}
.hero h1 {
  font-family: 'Plus Jakarta Sans', sans-serif;
  font-size: clamp(34px, 4.6vw, 52px);
  font-weight: 800; line-height: 1.1; letter-spacing: -0.025em;
  color: var(--text); margin-bottom: 16px;
}
.hero p.lead {
  font-size: 16px; color: var(--muted); max-width: 540px; margin-bottom: 28px;
}
.hero-cta { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; }

.hero-metrics {
  background: var(--surface); border: 1px solid var(--border);
  border-radius: 16px; padding: 24px;
  display: grid; grid-template-columns: 1fr 1fr; gap: 20px;
}
.metric-val {
  font-family: 'Plus Jakarta Sans', sans-serif; font-size: 28px; font-weight: 800;
  letter-spacing: -0.02em; color: var(--text); line-height: 1.15;
}
.metric-val.ok { color: #34d399; }
.metric-val.warn { color: #fbbf24; }
.metric-lbl { font-size: 12.5px; color: var(--muted); margin-top: 4px; }

.base-bar {
  margin-top: 22px; grid-column: 1 / -1;
  padding-top: 18px; border-top: 1px solid var(--border);
  display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap;
}
.base-bar span { font-size: 12px; color: var(--muted); }
.base-bar code { font-size: 12.5px; color: var(--accent-bright); word-break: break-all; }

/* Sections */
.section { padding: 52px 0; border-top: 1px solid rgba(148, 163, 184, 0.08); }
.section-head {
  display: flex; align-items: flex-end; justify-content: space-between; gap: 20px;
  margin-bottom: 28px; flex-wrap: wrap;
}
.section-head h2 {
  font-family: 'Plus Jakarta Sans', sans-serif;
  font-size: 26px; font-weight: 800; letter-spacing: -0.02em; color: var(--text);
}
.section-head p { font-size: 14px; color: var(--muted); margin-top: 6px; max-width: 560px; }

/* Flow Steps */
.steps-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; }
.step-box {
  background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); padding: 22px;
}
.step-num {
  font-family: 'JetBrains Mono', monospace; font-size: 12px; font-weight: 600;
  color: var(--accent-bright); margin-bottom: 10px;
}
.step-box h3 { font-size: 15.5px; font-weight: 700; margin-bottom: 6px; }
.step-box p { font-size: 13px; color: var(--muted); }

/* Catalog Controls */
.catalog-controls {
  display: flex; align-items: center; gap: 12px; flex-wrap: wrap; margin-bottom: 24px;
}
.search-box {
  position: relative; flex: 1; min-width: 220px; max-width: 340px;
}
.search-box input {
  width: 100%; padding: 10px 14px; border-radius: var(--radius-sm);
  background: var(--surface); border: 1px solid var(--border);
  color: var(--text); font-size: 13.5px; outline: none; transition: border-color .18s;
}
.search-box input:focus { border-color: var(--accent); }
.cat-tabs { display: flex; gap: 6px; flex-wrap: wrap; }
.cat-tab {
  padding: 7px 13px; border-radius: 999px; font-size: 12.5px; font-weight: 600;
  background: var(--surface); border: 1px solid var(--border); color: var(--muted);
  cursor: pointer; transition: all .18s;
}
.cat-tab:hover { color: var(--text); border-color: rgba(148,163,184,0.3); }
.cat-tab.active { background: var(--accent); color: var(--accent-ink); border-color: var(--accent); }

.status-filter {
  display: flex; gap: 4px; background: var(--surface); padding: 3px;
  border-radius: 9px; border: 1px solid var(--border);
}
.status-filter button {
  padding: 5px 11px; border: 0; border-radius: 6px; background: transparent;
  color: var(--muted); font-size: 12px; font-weight: 600; cursor: pointer;
}
.status-filter button.active { background: var(--surface-2); color: var(--text); }

/* Category Group */
.cat-group { margin-bottom: 34px; }
.cat-group-head {
  display: flex; align-items: center; justify-content: space-between;
  padding-bottom: 12px; margin-bottom: 16px; border-bottom: 1px solid var(--border);
}
.cat-group-title {
  display: flex; align-items: center; gap: 9px;
  font-family: 'Plus Jakarta Sans', sans-serif; font-size: 18px; font-weight: 700;
}
.cat-group-count { font-size: 12px; color: var(--muted); font-weight: 500; }

/* API Cards */
.api-grid {
  display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px;
}
.api-card {
  background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius);
  padding: 18px; display: flex; flex-direction: column; gap: 12px;
  transition: transform .16s ease, border-color .18s, background .18s;
}
.api-card:hover { transform: translateY(-2px); background: var(--surface-hover); border-color: rgba(148,163,184,0.28); }
.api-card.is-maint { background: rgba(245, 158, 11, 0.035); }
.api-card.is-disabled { opacity: 0.62; }
.api-card-top { display: flex; align-items: flex-start; justify-content: space-between; gap: 10px; }
.api-title-wrap { display: flex; align-items: center; gap: 10px; min-width: 0; }
.api-emoji {
  width: 36px; height: 36px; flex-shrink: 0; border-radius: 9px;
  background: var(--surface-2); display: grid; place-items: center; font-size: 17px;
}
.api-name { font-size: 15px; font-weight: 700; color: var(--text); line-height: 1.25; }
.api-path { font-size: 11.5px; color: var(--accent-bright); margin-top: 2px; word-break: break-all; }

.pill {
  display: inline-flex; align-items: center; gap: 5px;
  padding: 3px 9px; border-radius: 999px; font-size: 10.5px; font-weight: 700;
  letter-spacing: 0.04em; text-transform: uppercase; white-space: nowrap; flex-shrink: 0;
}
.pill-dot { width: 6px; height: 6px; border-radius: 50%; background: currentColor; }
.pill-ok { background: var(--ok-bg); color: #34d399; }
.pill-warn { background: var(--warn-bg); color: #fbbf24; }
.pill-err { background: var(--err-bg); color: #fb7185; }

.api-params { display: flex; gap: 6px; flex-wrap: wrap; }
.param-tag {
  font-family: 'JetBrains Mono', monospace; font-size: 11px;
  padding: 2px 7px; border-radius: 6px;
  background: rgba(148, 163, 184, 0.09); color: var(--text-soft);
}
.api-foot {
  margin-top: auto; padding-top: 12px; border-top: 1px solid rgba(148, 163, 184, 0.09);
  display: flex; align-items: center; justify-content: space-between; gap: 10px;
}
.price-box { display: flex; flex-direction: column; }
.price-main { font-family: 'Plus Jakarta Sans', sans-serif; font-size: 18px; font-weight: 800; color: var(--text); line-height: 1.1; }
.price-sub { font-size: 11px; color: var(--muted); }
.price-strike { text-decoration: line-through; color: var(--muted); font-size: 12px; font-weight: 500; margin-right: 4px; }

/* Code Examples */
.code-panel {
  background: var(--surface); border: 1px solid var(--border); border-radius: 16px; overflow: hidden;
}
.code-toolbar {
  display: flex; align-items: center; justify-content: space-between; gap: 14px;
  padding: 12px 16px; background: var(--surface-2); border-bottom: 1px solid var(--border);
  flex-wrap: wrap;
}
.lang-tabs { display: flex; gap: 4px; flex-wrap: wrap; }
.lang-tab {
  padding: 6px 12px; border: 0; border-radius: 7px; background: transparent;
  color: var(--muted); font-size: 12.5px; font-weight: 600; cursor: pointer;
}
.lang-tab.active { background: rgba(14, 165, 233, 0.16); color: var(--accent-bright); }
.code-controls { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.code-controls select {
  background: var(--bg); color: var(--text); border: 1px solid var(--border);
  padding: 6px 10px; border-radius: 8px; font-size: 12.5px; max-width: 240px;
}
.code-pre {
  padding: 20px; overflow-x: auto; font-family: 'JetBrains Mono', monospace;
  font-size: 12.5px; line-height: 1.65; color: #dbeafe; background: #080d14; margin: 0;
}

/* Error Codes Section */
.err-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 16px; }
.err-card {
  background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius);
  padding: 20px; display: flex; flex-direction: column; gap: 10px;
}
.err-head { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.err-code {
  font-family: 'JetBrains Mono', monospace; font-weight: 700; font-size: 15px;
  padding: 4px 10px; border-radius: 8px; min-width: 58px; text-align: center;
}
.err-code.ok { background: var(--ok-bg); color: #34d399; }
.err-code.warn, .err-code.maint { background: var(--warn-bg); color: #fbbf24; }
.err-code.err { background: var(--err-bg); color: #fb7185; }
.err-title { font-size: 15px; font-weight: 700; color: var(--text); }
.err-tag { font-family: 'JetBrains Mono', monospace; font-size: 10.5px; color: var(--muted); }
.err-desc { font-size: 13px; color: var(--text-soft); }
.err-meta { font-size: 12.5px; color: var(--muted); }
.err-meta strong { color: var(--text-soft); }
.err-json {
  background: #080d14; border-radius: 9px; padding: 10px 12px;
  font-family: 'JetBrains Mono', monospace; font-size: 11.5px; color: #bae6fd;
  overflow-x: auto; white-space: pre-wrap; word-break: break-word;
}

/* Reseller Banner */
.reseller-strip {
  background: var(--surface); border: 1px solid var(--border); border-radius: 16px;
  padding: 32px; display: flex; align-items: center; justify-content: space-between;
  gap: 24px; flex-wrap: wrap;
}
.reseller-strip h3 {
  font-family: 'Plus Jakarta Sans', sans-serif; font-size: 22px; font-weight: 800; margin-bottom: 6px;
}
.reseller-strip p { color: var(--muted); font-size: 14px; max-width: 560px; }

/* Footer */
.footer {
  padding: 36px 0 48px; border-top: 1px solid var(--border); margin-top: 32px;
  display: flex; justify-content: space-between; align-items: center; gap: 20px; flex-wrap: wrap;
  font-size: 13px; color: var(--muted);
}
.footer-links { display: flex; gap: 20px; flex-wrap: wrap; }
.footer-links a:hover { color: var(--text); }

/* Modals */
.modal-backdrop {
  position: fixed; inset: 0; z-index: 200; display: none;
  align-items: center; justify-content: center; padding: 16px;
  background: rgba(3, 6, 12, 0.78); backdrop-filter: blur(6px);
}
.modal-backdrop.show { display: flex; }
.modal {
  width: 100%; max-width: 540px; max-height: 92vh; overflow-y: auto;
  background: var(--surface); border: 1px solid rgba(148, 163, 184, 0.22);
  border-radius: 18px; padding: 24px;
  box-shadow: 0 32px 80px -24px rgba(0, 0, 0, 0.8);
}
.modal.wide { max-width: 760px; }
.modal-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 18px; }
.modal-head h3 { font-family: 'Plus Jakarta Sans', sans-serif; font-size: 19px; font-weight: 800; }
.modal-close {
  width: 32px; height: 32px; border-radius: 8px; border: 1px solid var(--border);
  background: transparent; color: var(--muted); font-size: 18px; cursor: pointer;
}
.modal-close:hover { color: var(--text); border-color: rgba(148,163,184,0.4); }

.field { margin-bottom: 14px; }
.field label { display: block; font-size: 12px; font-weight: 600; color: var(--text-soft); margin-bottom: 6px; }
.field input, .field select {
  width: 100%; padding: 10px 12px; border-radius: 9px;
  background: var(--bg); border: 1px solid var(--border); color: var(--text); font-size: 14px; outline: none;
}
.field input:focus { border-color: var(--accent); }
.field-hint { font-size: 11.5px; color: var(--muted); margin-top: 5px; }

.tab-row {
  display: flex; gap: 4px; background: var(--bg); padding: 4px; border-radius: 10px; margin-bottom: 18px;
}
.tab-btn {
  flex: 1; padding: 8px 12px; border: 0; border-radius: 7px; background: transparent;
  color: var(--muted); font-size: 13px; font-weight: 600; cursor: pointer;
}
.tab-btn.active { background: var(--surface-2); color: var(--text); }

/* Plan Picker */
.plan-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; margin: 12px 0 18px; }
.plan-opt {
  padding: 13px; border-radius: 11px; border: 1px solid var(--border);
  background: var(--bg); cursor: pointer; text-align: left; transition: all .15s;
}
.plan-opt:hover { border-color: rgba(148,163,184,0.35); }
.plan-opt.selected { border-color: var(--accent); background: rgba(14, 165, 233, 0.1); }
.plan-opt-name { font-size: 12.5px; font-weight: 600; color: var(--text-soft); }
.plan-opt-price { font-family: 'Plus Jakarta Sans', sans-serif; font-size: 19px; font-weight: 800; color: var(--text); margin-top: 2px; }

.quick-amts { display: flex; gap: 8px; flex-wrap: wrap; margin: 10px 0 16px; }
.qr-box { text-align: center; padding: 16px 0; }
.qr-box img { width: 220px; height: 220px; object-fit: contain; background: #fff; padding: 10px; border-radius: 14px; }

.key-reveal {
  background: #080d14; border: 1px solid var(--border); border-radius: 11px;
  padding: 14px; margin: 12px 0; word-break: break-all; font-size: 12.5px;
}

.order-row {
  background: var(--bg); border: 1px solid var(--border); border-radius: 12px;
  padding: 14px; margin-bottom: 10px;
}
.order-row-top { display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap; margin-bottom: 8px; }
.progress-bar { height: 5px; background: rgba(148,163,184,0.14); border-radius: 99px; overflow: hidden; margin: 8px 0; }
.progress-fill { height: 100%; background: var(--accent); }

.alert {
  padding: 11px 13px; border-radius: 9px; font-size: 13px; margin-bottom: 14px;
}
.alert-err { background: var(--err-bg); color: #fecdd3; }
.alert-ok { background: var(--ok-bg); color: #a7f3d0; }
.alert-warn { background: var(--warn-bg); color: #fde68a; }

.empty-state {
  text-align: center; padding: 44px 20px; color: var(--muted);
  background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius);
}

/* Toasts */
#toasts {
  position: fixed; bottom: 20px; right: 20px; z-index: 300;
  display: flex; flex-direction: column; gap: 8px; max-width: 340px;
}
.toast {
  padding: 12px 16px; border-radius: 10px; font-size: 13px; font-weight: 500;
  background: var(--surface-2); border: 1px solid rgba(148,163,184,0.25); color: var(--text);
  box-shadow: 0 18px 40px -16px rgba(0,0,0,0.8);
}
.toast.ok { border-color: rgba(16, 185, 129, 0.45); color: #a7f3d0; }
.toast.err { border-color: rgba(244, 63, 94, 0.45); color: #fecdd3; }

/* Responsive */
@media (max-width: 1024px) {
  .hero { grid-template-columns: 1fr; padding-top: 44px; }
  .api-grid { grid-template-columns: repeat(2, 1fr); }
  .steps-grid { grid-template-columns: repeat(2, 1fr); }
}
@media (max-width: 760px) {
  .nav-links { display: none; }
  .mobile-toggle { display: inline-flex; }
  .nav-links.open {
    display: flex; flex-direction: column; position: absolute; left: 0; right: 0; top: 100%;
    background: var(--surface); border-bottom: 1px solid var(--border); padding: 12px 24px;
    align-items: stretch;
  }
  .err-grid { grid-template-columns: 1fr; }
  .wrap { padding: 0 16px; }
  .nav-inner { padding: 12px 16px; }
  .nav-actions .btn-hide-sm { display: none; }
}
@media (max-width: 580px) {
  .api-grid, .steps-grid, .plan-grid { grid-template-columns: 1fr; }
  .hero-metrics { padding: 18px; }
  .reseller-strip { padding: 22px; }
}
</style>
</head>
<body>

<div class="maint-banner" id="globalMaintBanner">
  Global maintenance mode is active. Purchases and live API requests are temporarily paused.
</div>

<header class="nav">
  <div class="nav-inner">
    <a class="brand" href="/">
      <div class="brand-mark">SE</div>
      <div class="brand-name">SHAYAN_EXPLORER</div>
    </a>
    <nav class="nav-links" id="navLinks">
      <a href="#catalog">API Shop</a>
      <a href="/api">Status</a>
      <a href="#docs">Code Docs</a>
      <a href="#errors">Error Codes</a>
      <a href="/api/admin">Admin</a>
    </nav>
    <div class="nav-spacer"></div>
    <div class="nav-actions" id="navActions">
      <button class="btn btn-soft btn-sm" onclick="openFundModal()">+ Add Fund</button>
      <button class="btn btn-primary btn-sm" onclick="openAuthModal('login')">Sign In</button>
    </div>
    <button class="mobile-toggle" onclick="document.getElementById('navLinks').classList.toggle('open')" aria-label="Menu">☰</button>
  </div>
</header>

<main class="wrap">
  <!-- HERO -->
  <section class="hero">
    <div>
      <h1>Fast API access, live status, instant keys.</h1>
      <p class="lead">
        Browse every API available in the SHAYAN_EXPLORER marketplace at standard pricing. Add funds via FamPay UPI, purchase plans, monitor real-time maintenance status, and copy ready-to-run integration snippets.
      </p>
      <div class="hero-cta">
        <a href="#catalog" class="btn btn-primary btn-lg">Browse API Shop</a>
        <button class="btn btn-ghost btn-lg" onclick="openFundModal()">Add Wallet Fund</button>
        <a href="/api" class="btn btn-ghost btn-lg">Live /api Status</a>
      </div>
    </div>

    <div class="hero-metrics">
      <div>
        <div class="metric-val" id="mTotal">—</div>
        <div class="metric-lbl">Total API Endpoints</div>
      </div>
      <div>
        <div class="metric-val ok" id="mOnline">—</div>
        <div class="metric-lbl">Operational Now</div>
      </div>
      <div>
        <div class="metric-val warn" id="mMaint">—</div>
        <div class="metric-lbl">Under Maintenance</div>
      </div>
      <div>
        <div class="metric-val">5,000</div>
        <div class="metric-lbl">Requests Per Plan</div>
      </div>
      <div class="base-bar">
        <div>
          <span>API Base URL</span><br>
          <code class="mono" id="heroBaseUrl">loading...</code>
        </div>
        <button class="btn btn-ghost btn-sm" onclick="copyBase()">Copy</button>
      </div>
    </div>
  </section>

  <!-- HOW IT WORKS -->
  <section class="section" id="how">
    <div class="section-head">
      <div>
        <h2>How to Get Started</h2>
        <p>The exact same wallet and instant key delivery flow as the Telegram bot, directly on the web.</p>
      </div>
    </div>
    <div class="steps-grid">
      <div class="step-box">
        <div class="step-num">01 / ACCOUNT</div>
        <h3>Create Your Account</h3>
        <p>Sign up with a username and password to manage your wallet, orders, and API keys from one dashboard.</p>
      </div>
      <div class="step-box">
        <div class="step-num">02 / WALLET</div>
        <h3>Add Fund via UPI</h3>
        <p>Top up instantly using FamPay UPI QR code or payment link. Your balance credits automatically once verified.</p>
      </div>
      <div class="step-box">
        <div class="step-num">03 / PURCHASE</div>
        <h3>Select API &amp; Generate Key</h3>
        <p>Pick any operational API box, choose 1D to Lifetime validity, set your owner name, and get your key instantly.</p>
      </div>
      <div class="step-box">
        <div class="step-num">04 / INTEGRATE</div>
        <h3>Call the Endpoint</h3>
        <p>Use your key with cURL, Python, JavaScript, Node.js, PHP, or Go. Stop or resume keys anytime in My Keys.</p>
      </div>
    </div>
  </section>

  <!-- API CATALOG -->
  <section class="section" id="catalog">
    <div class="section-head">
      <div>
        <h2>API Shop &amp; Live Maintenance Status</h2>
        <p>Grouped by category. Maintenance toggles controlled in the Admin Panel update these boxes automatically.</p>
      </div>
      <div class="status-filter" id="statusFilter">
        <button class="active" data-status="all">All</button>
        <button data-status="operational">Operational</button>
        <button data-status="maintenance">Maintenance</button>
      </div>
    </div>

    <div class="catalog-controls">
      <div class="search-box">
        <input type="search" id="apiSearch" placeholder="Search API name, endpoint, or param..." oninput="renderCatalog()">
      </div>
      <div class="cat-tabs" id="catTabs"></div>
    </div>

    <div id="catalogMount">
      <div class="empty-state">Loading live API catalog...</div>
    </div>
  </section>

  <!-- RESELLER STRIP -->
  <section class="section" id="reseller">
    <div class="reseller-strip">
      <div>
        <h3>Become a Reseller — 50% OFF Every API</h3>
        <p id="resellerCopy">Activate the 30-day reseller tier from your wallet balance to unlock automatic half-price rates across every API in the shop.</p>
      </div>
      <button class="btn btn-primary btn-lg" id="resellerBtn" onclick="upgradeReseller()">Upgrade to Reseller</button>
    </div>
  </section>

  <!-- CODE EXAMPLES -->
  <section class="section" id="docs">
    <div class="section-head">
      <div>
        <h2>Integration Code Examples</h2>
        <p>Switch between endpoints and languages. Replace <code class="mono">YOUR_API_KEY</code> with a purchased key from My Keys.</p>
      </div>
    </div>
    <div class="code-panel">
      <div class="code-toolbar">
        <div class="lang-tabs" id="langTabs">
          <button class="lang-tab active" data-lang="curl">cURL</button>
          <button class="lang-tab" data-lang="python">Python</button>
          <button class="lang-tab" data-lang="javascript">JavaScript</button>
          <button class="lang-tab" data-lang="nodejs">Node.js</button>
          <button class="lang-tab" data-lang="php">PHP</button>
          <button class="lang-tab" data-lang="go">Go</button>
        </div>
        <div class="code-controls">
          <select id="codeEndpointSelect" onchange="renderCodeSnippet()"></select>
          <button class="btn btn-soft btn-sm" onclick="copyCodeSnippet()">Copy Code</button>
        </div>
      </div>
      <pre class="code-pre" id="codeOutput"></pre>
    </div>
  </section>

  <!-- ERROR CODES -->
  <section class="section" id="errors">
    <div class="section-head">
      <div>
        <h2>HTTP &amp; API Error Codes Guide</h2>
        <p>Understand every status code and JSON error returned by the gateway—plus exactly how to resolve it.</p>
      </div>
      <div class="search-box" style="max-width:260px">
        <input type="search" id="errSearch" placeholder="Filter code (e.g. 404, 503)..." oninput="renderErrors()">
      </div>
    </div>
    <div class="err-grid" id="errGrid"></div>
  </section>

  <!-- FOOTER -->
  <footer class="footer">
    <div><strong style="color:var(--text)">SHAYAN_EXPLORER</strong> · API Marketplace &amp; Gateway</div>
    <div class="footer-links">
      <a href="#catalog">Shop</a>
      <a href="/api">API Status</a>
      <a href="/api?format=json" target="_blank">JSON Index</a>
      <a href="#errors">Error Codes</a>
      <a href="/api/admin">Admin Panel</a>
      <a id="footerTg" href="https://t.me/asgardx5" target="_blank">Support</a>
    </div>
  </footer>
</main>

<div id="toasts"></div>

<!-- AUTH MODAL -->
<div class="modal-backdrop" id="authModal">
  <div class="modal">
    <div class="modal-head">
      <h3 id="authTitle">Sign In</h3>
      <button class="modal-close" onclick="closeModal('authModal')">×</button>
    </div>
    <div class="tab-row">
      <button class="tab-btn active" id="tabLogin" onclick="switchAuthTab('login')">Sign In</button>
      <button class="tab-btn" id="tabRegister" onclick="switchAuthTab('register')">Create Account</button>
    </div>
    <div id="authErr" class="alert alert-err" style="display:none"></div>
    <form onsubmit="submitAuth(event)">
      <div class="field">
        <label>Username</label>
        <input id="authUser" required autocomplete="username" placeholder="e.g. shayan_dev">
      </div>
      <div class="field" id="authEmailWrap" style="display:none">
        <label>Email (optional)</label>
        <input id="authEmail" type="email" placeholder="you@example.com">
      </div>
      <div class="field">
        <label>Password</label>
        <input id="authPass" type="password" required autocomplete="current-password" placeholder="Minimum 6 characters">
      </div>
      <button class="btn btn-primary" style="width:100%" id="authSubmitBtn">Sign In</button>
    </form>
  </div>
</div>

<!-- ADD FUND MODAL -->
<div class="modal-backdrop" id="fundModal">
  <div class="modal">
    <div class="modal-head">
      <h3>Add Fund (FamPay UPI)</h3>
      <button class="modal-close" onclick="closeFundModal()">×</button>
    </div>
    <div id="fundErr" class="alert alert-err" style="display:none"></div>
    <div id="fundFormStep">
      <div class="field">
        <label>Deposit Amount (₹)</label>
        <input id="fundAmt" type="number" min="1" max="100000" step="1" placeholder="100">
        <div class="field-hint">Minimum ₹1 · Maximum ₹100,000 · Verified automatically.</div>
      </div>
      <div class="quick-amts">
        <button class="btn btn-ghost btn-sm" onclick="document.getElementById('fundAmt').value=50">₹50</button>
        <button class="btn btn-ghost btn-sm" onclick="document.getElementById('fundAmt').value=100">₹100</button>
        <button class="btn btn-ghost btn-sm" onclick="document.getElementById('fundAmt').value=250">₹250</button>
        <button class="btn btn-ghost btn-sm" onclick="document.getElementById('fundAmt').value=500">₹500</button>
        <button class="btn btn-ghost btn-sm" onclick="document.getElementById('fundAmt').value=1000">₹1000</button>
      </div>
      <button class="btn btn-primary" style="width:100%" id="fundGenBtn" onclick="createFundOrder()">Generate UPI QR Code</button>
    </div>
    <div id="fundQrStep" style="display:none">
      <div class="qr-box">
        <div style="font-size:15px;font-weight:700;margin-bottom:10px">Scan to pay <span id="fundPayLabel" style="color:#34d399">₹0</span></div>
        <img id="fundQrImg" src="" alt="FamPay UPI QR Code">
        <div id="fundStatusText" style="margin-top:12px;font-size:13px;color:var(--muted)">Waiting for payment confirmation...</div>
        <div style="display:flex;gap:8px;justify-content:center;flex-wrap:wrap;margin-top:14px">
          <a id="fundPayLink" href="#" target="_blank" class="btn btn-primary btn-sm">Open Payment Link</a>
          <button class="btn btn-ghost btn-sm" onclick="checkFundNow()">Check Status Now</button>
        </div>
      </div>
    </div>
    <div id="fundDoneStep" style="display:none;text-align:center;padding:12px 0">
      <div class="alert alert-ok" id="fundDoneMsg">Payment received!</div>
      <button class="btn btn-primary" onclick="closeFundModal()">Back to Shop</button>
    </div>
  </div>
</div>

<!-- BUY / PRODUCT DETAIL MODAL -->
<div class="modal-backdrop" id="buyModal">
  <div class="modal">
    <div class="modal-head">
      <h3 id="buyTitle">API Details</h3>
      <button class="modal-close" onclick="closeModal('buyModal')">×</button>
    </div>
    <div id="buyErr" class="alert alert-err" style="display:none"></div>
    <div id="buyBody">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;margin-bottom:10px">
        <code class="mono" style="font-size:12.5px;color:var(--accent-bright)" id="buyEndpointUrl"></code>
        <span id="buyStatusPill"></span>
      </div>
      <p style="font-size:13px;color:var(--muted);margin-bottom:14px" id="buyDesc"></p>

      <div style="font-size:12px;font-weight:700;color:var(--text-soft);text-transform:uppercase;letter-spacing:0.06em">Choose Plan (5,000 Requests)</div>
      <div class="plan-grid" id="planGrid"></div>

      <div class="field">
        <label>Key Name / Owner (<code class="mono">by</code> field in JSON response)</label>
        <input id="buyKeyName" maxlength="40" placeholder="e.g. MyApp or Shayan">
      </div>
      <div style="display:flex;justify-content:space-between;align-items:center;font-size:13px;color:var(--muted);margin-bottom:14px">
        <span>Your wallet: <strong id="buyWalletBal" style="color:#6ee7b7">Sign in required</strong></span>
        <span>Total: <strong id="buyTotalPrice" style="color:var(--text);font-size:16px">₹0</strong></span>
      </div>
      <div style="display:flex;gap:10px">
        <button class="btn btn-primary" style="flex:1" id="buyConfirmBtn" onclick="confirmBuy()">Purchase &amp; Generate Key</button>
        <button class="btn btn-soft" onclick="closeModal('buyModal');openFundModal()">+ Fund</button>
      </div>
    </div>

    <div id="buySuccess" style="display:none">
      <div class="alert alert-ok">API key generated and ready to use immediately.</div>
      <div class="field">
        <label>Your API Key</label>
        <div class="key-reveal mono" id="boughtKey"></div>
        <button class="btn btn-soft btn-sm" onclick="copyText(document.getElementById('boughtKey').textContent)">Copy API Key</button>
      </div>
      <div class="field">
        <label>Ready Endpoint URL</label>
        <div class="key-reveal mono" id="boughtUrl"></div>
        <button class="btn btn-ghost btn-sm" onclick="copyText(document.getElementById('boughtUrl').textContent)">Copy Endpoint</button>
      </div>
      <button class="btn btn-primary" style="width:100%;margin-top:8px" onclick="closeModal('buyModal');openAccountModal('orders')">View in My Keys</button>
    </div>
  </div>
</div>

<!-- ACCOUNT / MY KEYS MODAL -->
<div class="modal-backdrop" id="accountModal">
  <div class="modal wide">
    <div class="modal-head">
      <h3 id="accTitle">My Account</h3>
      <button class="modal-close" onclick="closeModal('accountModal')">×</button>
    </div>
    <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;padding:14px;background:var(--bg);border:1px solid var(--border);border-radius:12px;margin-bottom:16px">
      <div>
        <div style="font-size:12px;color:var(--muted)">Wallet Balance</div>
        <div style="font-size:24px;font-weight:800;color:#34d399" id="accWallet">₹0.00</div>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap">
        <button class="btn btn-primary btn-sm" onclick="closeModal('accountModal');openFundModal()">+ Add Fund</button>
        <button class="btn btn-ghost btn-sm" onclick="doLogout()">Logout</button>
      </div>
    </div>
    <div class="tab-row">
      <button class="tab-btn active" id="accTabOrders" onclick="switchAccTab('orders')">My Keys &amp; Orders</button>
      <button class="tab-btn" id="accTabTxns" onclick="switchAccTab('txns')">Wallet History</button>
    </div>
    <div id="accOrdersPane"></div>
    <div id="accTxnsPane" style="display:none"></div>
  </div>
</div>

<script>
const STATE = {
  catalog: null,
  items: [],
  errors: [],
  user: null,
  activeCat: 'all',
  activeStatus: 'all',
  activeLang: 'curl',
  authMode: 'login',
  selectedProduct: null,
  selectedPlan: '1m',
  pendingOrderId: null,
  fundTimer: null,
};

const PLAN_LABELS = { '1d': '1 Day', '1w': '1 Week', '1m': '1 Month', '3m': '3 Months', 'lt': 'Lifetime' };
const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

function toast(msg, type = 'ok') {
  const el = document.createElement('div');
  el.className = 'toast ' + type;
  el.textContent = msg;
  document.getElementById('toasts').appendChild(el);
  setTimeout(() => el.remove(), 3200);
}

async function copyText(t) {
  try {
    await navigator.clipboard.writeText(t);
    toast('Copied to clipboard');
  } catch {
    const ta = document.createElement('textarea');
    ta.value = t; document.body.appendChild(ta); ta.select();
    document.execCommand('copy'); ta.remove();
    toast('Copied to clipboard');
  }
}
function copyBase() { if (STATE.catalog) copyText(STATE.catalog.api_base); }

function openModal(id) { document.getElementById(id).classList.add('show'); }
function closeModal(id) { document.getElementById(id).classList.remove('show'); }

async function loadCatalog() {
  const r = await fetch('/web/api/catalog', { credentials: 'same-origin' });
  const d = await r.json();
  if (!d.ok) return;
  STATE.catalog = d;
  STATE.items = d.items || [];
  STATE.errors = d.error_codes || [];
  STATE.user = d.user || null;

  document.getElementById('mTotal').textContent = d.summary.total;
  document.getElementById('mOnline').textContent = d.summary.operational;
  document.getElementById('mMaint').textContent = d.summary.maintenance;
  document.getElementById('heroBaseUrl').textContent = d.api_base;
  document.getElementById('footerTg').href = d.telegram_url;
  document.getElementById('globalMaintBanner').classList.toggle('show', !!d.global_maintenance);

  const rsBtn = document.getElementById('resellerBtn');
  if (STATE.user && STATE.user.reseller_active) {
    document.getElementById('resellerCopy').textContent = 'Your Reseller plan is active. All prices across the shop reflect your 50% discount.';
    rsBtn.textContent = 'Reseller Active (50% OFF)';
    rsBtn.disabled = true;
  } else {
    document.getElementById('resellerCopy').textContent = `Pay ₹${d.reseller_price} from your wallet for 30 days of automatic 50% OFF pricing on every API in the shop.`;
    rsBtn.textContent = `Upgrade for ₹${d.reseller_price} / 30d`;
    rsBtn.disabled = false;
  }

  renderNav();
  renderCatTabs();
  renderCatalog();
  populateCodePicker();
  renderCodeSnippet();
  renderErrors();
}

function renderNav() {
  const box = document.getElementById('navActions');
  if (STATE.user) {
    box.innerHTML =
      `<button class="wallet-pill" onclick="openAccountModal('orders')" title="Wallet & My Keys">` +
        `<span>${esc(STATE.user.username)}</span>` +
        `<strong>₹${Number(STATE.user.wallet).toFixed(2)}</strong>` +
      `</button>` +
      `<button class="btn btn-soft btn-sm btn-hide-sm" onclick="openFundModal()">+ Fund</button>` +
      `<button class="btn btn-ghost btn-sm" onclick="openAccountModal('orders')">My Keys</button>`;
  } else {
    box.innerHTML =
      `<button class="btn btn-soft btn-sm" onclick="openFundModal()">+ Add Fund</button>` +
      `<button class="btn btn-primary btn-sm" onclick="openAuthModal('login')">Sign In</button>`;
  }
}

function renderCatTabs() {
  const seen = new Map();
  STATE.items.forEach(it => {
    if (!seen.has(it.category_key)) seen.set(it.category_key, { key: it.category_key, label: it.category, order: it.category_order });
  });
  const sorted = Array.from(seen.values()).sort((a, b) => a.order - b.order);
  const html = [`<button class="cat-tab ${STATE.activeCat === 'all' ? 'active' : ''}" onclick="setCat('all')">All (${STATE.items.length})</button>`]
    .concat(sorted.map(c => `<button class="cat-tab ${STATE.activeCat === c.key ? 'active' : ''}" onclick="setCat('${c.key}')">${esc(c.label)}</button>`));
  document.getElementById('catTabs').innerHTML = html.join('');
}

function setCat(k) { STATE.activeCat = k; renderCatTabs(); renderCatalog(); }

document.getElementById('statusFilter').addEventListener('click', e => {
  const b = e.target.closest('button[data-status]');
  if (!b) return;
  document.querySelectorAll('#statusFilter button').forEach(x => x.classList.remove('active'));
  b.classList.add('active');
  STATE.activeStatus = b.dataset.status;
  renderCatalog();
});

function renderCatalog() {
  const q = (document.getElementById('apiSearch').value || '').trim().toLowerCase();
  const isRes = !!(STATE.user && STATE.user.reseller_active);
  const filtered = STATE.items.filter(it => {
    if (STATE.activeCat !== 'all' && it.category_key !== STATE.activeCat) return false;
    if (STATE.activeStatus === 'operational' && it.state !== 'operational') return false;
    if (STATE.activeStatus === 'maintenance' && it.state !== 'maintenance') return false;
    if (q) {
      const hay = `${it.name} ${it.endpoint_id} ${it.category} ${it.params.join(' ')}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  const mount = document.getElementById('catalogMount');
  if (!filtered.length) {
    mount.innerHTML = `<div class="empty-state">No APIs match your current filters.</div>`;
    return;
  }

  const groups = new Map();
  filtered.forEach(it => {
    if (!groups.has(it.category_key)) {
      groups.set(it.category_key, { label: it.category, icon: it.category_icon, order: it.category_order, list: [] });
    }
    groups.get(it.category_key).list.push(it);
  });

  const out = Array.from(groups.values()).sort((a, b) => a.order - b.order).map(g => {
    const cards = g.list.map(it => {
      let pill = `<span class="pill pill-ok"><span class="pill-dot"></span>Live</span>`;
      let cardCls = 'api-card';
      let btnHtml = `<button class="btn btn-primary btn-sm" onclick="openBuyModal(${it.id})">Buy / Details</button>`;
      if (it.state === 'maintenance') {
        pill = `<span class="pill pill-warn"><span class="pill-dot"></span>Maintenance</span>`;
        cardCls += ' is-maint';
        btnHtml = `<button class="btn btn-ghost btn-sm" disabled>Maintenance</button>`;
      } else if (it.state === 'disabled') {
        pill = `<span class="pill pill-err"><span class="pill-dot"></span>Offline</span>`;
        cardCls += ' is-disabled';
        btnHtml = `<button class="btn btn-ghost btn-sm" disabled>Unavailable</button>`;
      }
      const pNormal = it.min_price;
      const pShow = isRes ? pNormal * 0.5 : pNormal;
      const priceHtml = pNormal > 0
        ? (isRes
            ? `<div class="price-main"><span class="price-strike">₹${pNormal}</span>₹${pShow}</div><div class="price-sub">from · 50% off</div>`
            : `<div class="price-main">₹${pShow}+</div><div class="price-sub">starting / 1 day</div>`)
        : `<div class="price-main">Custom</div><div class="price-sub">contact support</div>`;

      const paramTags = it.params.map(pr => `<span class="param-tag">?${esc(pr)}</span>`).join('');
      return `
        <article class="${cardCls}">
          <div class="api-card-top">
            <div class="api-title-wrap">
              <div class="api-emoji">${esc(it.emoji)}</div>
              <div style="min-width:0">
                <div class="api-name">${esc(it.name)}</div>
                <div class="api-path mono">/api/${esc(it.endpoint_id)}</div>
              </div>
            </div>
            ${pill}
          </div>
          <div class="api-params">${paramTags}</div>
          <div class="api-foot">
            <div class="price-box">${priceHtml}</div>
            ${btnHtml}
          </div>
        </article>`;
    }).join('');
    return `
      <div class="cat-group">
        <div class="cat-group-head">
          <div class="cat-group-title"><span>${esc(g.icon)}</span>${esc(g.label)}</div>
          <div class="cat-group-count">${g.list.length} endpoint${g.list.length === 1 ? '' : 's'}</div>
        </div>
        <div class="api-grid">${cards}</div>
      </div>`;
  }).join('');
  mount.innerHTML = out;
}

/* Code Examples */
function populateCodePicker() {
  const sel = document.getElementById('codeEndpointSelect');
  const prev = sel.value;
  sel.innerHTML = STATE.items.map(it => `<option value="${esc(it.endpoint_id)}">${esc(it.name)} (/api/${esc(it.endpoint_id)})</option>`).join('');
  if (prev && STATE.items.some(i => i.endpoint_id === prev)) sel.value = prev;
}

document.getElementById('langTabs').addEventListener('click', e => {
  const b = e.target.closest('button[data-lang]');
  if (!b) return;
  document.querySelectorAll('#langTabs .lang-tab').forEach(x => x.classList.remove('active'));
  b.classList.add('active');
  STATE.activeLang = b.dataset.lang;
  renderCodeSnippet();
});

function renderCodeSnippet() {
  const eid = document.getElementById('codeEndpointSelect').value;
  const item = STATE.items.find(i => i.endpoint_id === eid) || STATE.items[0];
  if (!item || !STATE.catalog) return;
  const url = item.sample_url;
  const basePath = `${STATE.catalog.api_base}/${item.endpoint_id}`;
  const paramObj = {};
  item.params.forEach(p => { paramObj[p] = `YOUR_${p.toUpperCase()}`; });
  const pyParams = JSON.stringify({ key: 'YOUR_API_KEY', ...paramObj }, null, 2);
  const lang = STATE.activeLang;
  let code = '';
  if (lang === 'curl') {
    code = `curl -sS -X GET "${url}" \\\n  -H "Accept: application/json"`;
  } else if (lang === 'python') {
    code = `import requests\n\nurl = "${basePath}"\nparams = ${pyParams}\n\nresp = requests.get(url, params=params, timeout=45)\nif resp.status_code == 200:\n    print(resp.json())\nelif resp.status_code == 503:\n    print("API under maintenance:", resp.json())\nelse:\n    print(f"Error {resp.status_code}:", resp.json())`;
  } else if (lang === 'javascript') {
    code = `const url = "${url}";\n\nconst res = await fetch(url, { headers: { Accept: "application/json" } });\nconst data = await res.json();\n\nif (!res.ok) {\n  console.error(\`HTTP \${res.status}:\`, data.message || data.error);\n} else {\n  console.log(data);\n}`;
  } else if (lang === 'nodejs') {
    code = `import axios from "axios";\n\ntry {\n  const { data } = await axios.get("${basePath}", {\n    params: ${pyParams},\n    timeout: 45000,\n  });\n  console.log(data);\n} catch (err) {\n  console.error(err.response?.status, err.response?.data || err.message);\n}`;
  } else if (lang === 'php') {
    code = `<?php\n$url = "${url}";\n$ch = curl_init($url);\ncurl_setopt($ch, CURLOPT_RETURNTRANSFER, true);\ncurl_setopt($ch, CURLOPT_TIMEOUT, 45);\n$response = curl_exec($ch);\n$status = curl_getinfo($ch, CURLINFO_HTTP_CODE);\ncurl_close($ch);\n\necho "HTTP $status\\n" . $response;\n?>`;
  } else if (lang === 'go') {
    code = `package main\n\nimport (\n\t"fmt"\n\t"io"\n\t"net/http"\n\t"time"\n)\n\nfunc main() {\n\tclient := &http.Client{Timeout: 45 * time.Second}\n\tresp, err := client.Get("${url}")\n\tif err != nil {\n\t\tpanic(err)\n\t}\n\tdefer resp.Body.Close()\n\tbody, _ := io.ReadAll(resp.Body)\n\tfmt.Printf("HTTP %d\\n%s\\n", resp.StatusCode, string(body))\n}`;
  }
  document.getElementById('codeOutput').textContent = code;
}

function copyCodeSnippet() { copyText(document.getElementById('codeOutput').textContent); }

/* Error Codes */
function renderErrors() {
  const q = (document.getElementById('errSearch').value || '').trim().toLowerCase();
  const list = STATE.errors.filter(e => {
    if (!q) return true;
    return `${e.code} ${e.tag} ${e.title} ${e.meaning} ${e.fix}`.toLowerCase().includes(q);
  });
  const grid = document.getElementById('errGrid');
  if (!list.length) {
    grid.innerHTML = `<div class="empty-state" style="grid-column:1/-1">No matching error code.</div>`;
    return;
  }
  grid.innerHTML = list.map(e => `
    <article class="err-card">
      <div class="err-head">
        <span class="err-code ${esc(e.level)}">${e.code}</span>
        <div>
          <div class="err-title">${esc(e.title)}</div>
          <div class="err-tag">${esc(e.tag)}</div>
        </div>
      </div>
      <div class="err-desc">${esc(e.meaning)}</div>
      <div class="err-meta"><strong>Common cause:</strong> ${esc(e.cause)}</div>
      <div class="err-meta"><strong>How to fix:</strong> ${esc(e.fix)}</div>
      <pre class="err-json">${esc(e.sample)}</pre>
    </article>`).join('');
}

/* Auth */
function openAuthModal(mode = 'login') {
  switchAuthTab(mode);
  document.getElementById('authErr').style.display = 'none';
  openModal('authModal');
}
function switchAuthTab(mode) {
  STATE.authMode = mode;
  document.getElementById('tabLogin').classList.toggle('active', mode === 'login');
  document.getElementById('tabRegister').classList.toggle('active', mode === 'register');
  document.getElementById('authTitle').textContent = mode === 'login' ? 'Sign In' : 'Create Account';
  document.getElementById('authSubmitBtn').textContent = mode === 'login' ? 'Sign In' : 'Create Account';
  document.getElementById('authEmailWrap').style.display = mode === 'register' ? 'block' : 'none';
}
async function submitAuth(e) {
  e.preventDefault();
  const err = document.getElementById('authErr');
  err.style.display = 'none';
  const endpoint = STATE.authMode === 'login' ? '/web/api/auth/login' : '/web/api/auth/register';
  const payload = {
    username: document.getElementById('authUser').value.trim(),
    password: document.getElementById('authPass').value,
    email: document.getElementById('authEmail').value.trim(),
  };
  const r = await fetch(endpoint, {
    method: 'POST', credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  const d = await r.json();
  if (!d.ok) {
    err.textContent = d.error || 'Authentication failed';
    err.style.display = 'block';
    return;
  }
  closeModal('authModal');
  toast(`Welcome, ${d.user.username}`);
  await loadCatalog();
}
async function doLogout() {
  await fetch('/web/api/auth/logout', { method: 'POST', credentials: 'same-origin' });
  closeModal('accountModal');
  toast('Signed out');
  await loadCatalog();
}

/* Add Fund Flow */
function openFundModal() {
  if (!STATE.user) {
    toast('Sign in or create an account to add funds', 'err');
    openAuthModal('register');
    return;
  }
  clearInterval(STATE.fundTimer);
  document.getElementById('fundErr').style.display = 'none';
  document.getElementById('fundFormStep').style.display = 'block';
  document.getElementById('fundQrStep').style.display = 'none';
  document.getElementById('fundDoneStep').style.display = 'none';
  openModal('fundModal');
}
function closeFundModal() {
  clearInterval(STATE.fundTimer);
  STATE.pendingOrderId = null;
  closeModal('fundModal');
}
async function createFundOrder() {
  const err = document.getElementById('fundErr');
  err.style.display = 'none';
  const amt = parseFloat(document.getElementById('fundAmt').value);
  if (!amt || amt < 1) {
    err.textContent = 'Enter a valid amount (minimum ₹1).';
    err.style.display = 'block';
    return;
  }
  const btn = document.getElementById('fundGenBtn');
  btn.disabled = true; btn.textContent = 'Generating QR...';
  try {
    const r = await fetch('/web/api/fund/create', {
      method: 'POST', credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ amount: amt }),
    });
    const d = await r.json();
    if (!d.ok) {
      err.textContent = d.error || 'Could not create payment order';
      err.style.display = 'block';
      return;
    }
    STATE.pendingOrderId = d.order_id;
    document.getElementById('fundPayLabel').textContent = `₹${d.payable_amount}`;
    const img = document.getElementById('fundQrImg');
    if (d.qr_url) { img.src = d.qr_url; img.style.display = 'inline-block'; }
    else { img.style.display = 'none'; }
    const payLink = document.getElementById('fundPayLink');
    if (d.checkout_url) { payLink.href = d.checkout_url; payLink.style.display = 'inline-flex'; }
    else { payLink.style.display = 'none'; }

    document.getElementById('fundFormStep').style.display = 'none';
    document.getElementById('fundQrStep').style.display = 'block';
    document.getElementById('fundStatusText').textContent = 'Waiting for UPI payment confirmation...';

    clearInterval(STATE.fundTimer);
    STATE.fundTimer = setInterval(checkFundNow, 3000);
  } finally {
    btn.disabled = false; btn.textContent = 'Generate UPI QR Code';
  }
}
async function checkFundNow() {
  if (!STATE.pendingOrderId) return;
  const r = await fetch('/web/api/fund/status/' + encodeURIComponent(STATE.pendingOrderId), { credentials: 'same-origin' });
  const d = await r.json();
  if (!d.ok) return;
  if (d.state === 'success') {
    clearInterval(STATE.fundTimer);
    STATE.pendingOrderId = null;
    document.getElementById('fundQrStep').style.display = 'none';
    document.getElementById('fundDoneStep').style.display = 'block';
    document.getElementById('fundDoneMsg').textContent = `Payment confirmed! New wallet balance: ₹${Number(d.wallet).toFixed(2)}`;
    toast(`₹${d.amount} added to wallet`);
    await loadCatalog();
  } else if (d.state === 'expired' || d.state === 'failed') {
    clearInterval(STATE.fundTimer);
    document.getElementById('fundStatusText').textContent = 'Payment expired. Close and generate a fresh QR.';
  }
}

/* Buy Modal */
function openBuyModal(pid) {
  const it = STATE.items.find(x => x.id === pid);
  if (!it) return;
  STATE.selectedProduct = it;
  document.getElementById('buyErr').style.display = 'none';
  document.getElementById('buyBody').style.display = 'block';
  document.getElementById('buySuccess').style.display = 'none';
  document.getElementById('buyTitle').textContent = `${it.emoji} ${it.name}`;
  document.getElementById('buyEndpointUrl').textContent = `/api/${it.endpoint_id}?key=YOUR_KEY&${it.params.map(p => p + '=VALUE').join('&')}`;
  document.getElementById('buyDesc').textContent = it.description || 'Instant API key with 5,000 requests.';
  document.getElementById('buyStatusPill').innerHTML = it.state === 'operational'
    ? `<span class="pill pill-ok"><span class="pill-dot"></span>Live</span>`
    : `<span class="pill pill-warn"><span class="pill-dot"></span>Maintenance</span>`;
  document.getElementById('buyKeyName').value = STATE.user ? STATE.user.username : '';
  document.getElementById('buyWalletBal').textContent = STATE.user ? `₹${Number(STATE.user.wallet).toFixed(2)}` : 'Sign in required';

  const isRes = !!(STATE.user && STATE.user.reseller_active);
  const avail = ['1d', '1w', '1m', '3m', 'lt'].filter(k => (it.prices[k] || 0) > 0);
  STATE.selectedPlan = avail.includes('1m') ? '1m' : (avail[0] || '1d');

  document.getElementById('planGrid').innerHTML = avail.map(k => {
    const p = isRes ? it.reseller_prices[k] : it.prices[k];
    return `
      <button type="button" class="plan-opt ${STATE.selectedPlan === k ? 'selected' : ''}" data-plan="${k}" onclick="selectPlan('${k}')">
        <div class="plan-opt-name">${PLAN_LABELS[k]}</div>
        <div class="plan-opt-price">₹${p}</div>
      </button>`;
  }).join('');
  updateBuyTotal();
  openModal('buyModal');
}
function selectPlan(k) {
  STATE.selectedPlan = k;
  document.querySelectorAll('#planGrid .plan-opt').forEach(b => b.classList.toggle('selected', b.dataset.plan === k));
  updateBuyTotal();
}
function updateBuyTotal() {
  const it = STATE.selectedProduct;
  if (!it) return;
  const isRes = !!(STATE.user && STATE.user.reseller_active);
  const p = isRes ? it.reseller_prices[STATE.selectedPlan] : it.prices[STATE.selectedPlan];
  document.getElementById('buyTotalPrice').textContent = `₹${p || 0}`;
}
async function confirmBuy() {
  if (!STATE.user) {
    closeModal('buyModal');
    toast('Sign in to purchase an API key', 'err');
    openAuthModal('register');
    return;
  }
  const err = document.getElementById('buyErr');
  err.style.display = 'none';
  const btn = document.getElementById('buyConfirmBtn');
  btn.disabled = true; btn.textContent = 'Processing...';
  try {
    const r = await fetch('/web/api/buy', {
      method: 'POST', credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        product_id: STATE.selectedProduct.id,
        plan: STATE.selectedPlan,
        key_name: document.getElementById('buyKeyName').value.trim(),
      }),
    });
    const d = await r.json();
    if (!d.ok) {
      err.textContent = d.error || 'Purchase failed';
      err.style.display = 'block';
      return;
    }
    document.getElementById('buyBody').style.display = 'none';
    document.getElementById('buySuccess').style.display = 'block';
    document.getElementById('boughtKey').textContent = d.order.api_key;
    document.getElementById('boughtUrl').textContent = d.order.endpoint_urls[0] || '';
    toast('API key generated!');
    await loadCatalog();
  } finally {
    btn.disabled = false; btn.textContent = 'Purchase & Generate Key';
  }
}

/* Reseller */
async function upgradeReseller() {
  if (!STATE.user) {
    toast('Sign in first to upgrade', 'err');
    openAuthModal('register');
    return;
  }
  if (!confirm(`Activate 30-day Reseller (50% OFF) for ₹${STATE.catalog.reseller_price} from your wallet?`)) return;
  const r = await fetch('/web/api/reseller/upgrade', { method: 'POST', credentials: 'same-origin' });
  const d = await r.json();
  if (!d.ok) {
    toast(d.error || 'Upgrade failed', 'err');
    if (d.code === 'INSUFFICIENT_BALANCE') openFundModal();
    return;
  }
  toast('Reseller activated! 50% OFF unlocked.');
  await loadCatalog();
}

/* Account / My Keys */
async function openAccountModal(tab = 'orders') {
  if (!STATE.user) { openAuthModal('login'); return; }
  switchAccTab(tab);
  openModal('accountModal');
  await loadAccountData();
}
function switchAccTab(tab) {
  document.getElementById('accTabOrders').classList.toggle('active', tab === 'orders');
  document.getElementById('accTabTxns').classList.toggle('active', tab === 'txns');
  document.getElementById('accOrdersPane').style.display = tab === 'orders' ? 'block' : 'none';
  document.getElementById('accTxnsPane').style.display = tab === 'txns' ? 'block' : 'none';
}
async function loadAccountData() {
  const r = await fetch('/web/api/me', { credentials: 'same-origin' });
  const d = await r.json();
  if (!d.ok || !d.user) return;
  STATE.user = d.user;
  document.getElementById('accTitle').textContent = `Account · ${d.user.username}`;
  document.getElementById('accWallet').textContent = `₹${Number(d.user.wallet).toFixed(2)}`;

  const op = document.getElementById('accOrdersPane');
  if (!d.orders.length) {
    op.innerHTML = `<div class="empty-state">No API keys purchased yet. Add funds and buy your first API from the shop.</div>`;
  } else {
    op.innerHTML = d.orders.map(o => {
      const used = Number(o.req_count || 0);
      const lim = Number(o.req_limit || 5000);
      const pct = lim > 0 ? Math.min(100, Math.round((used / lim) * 100)) : 0;
      const pill = o.expired
        ? `<span class="pill pill-err">Expired</span>`
        : (o.status === 'stopped' ? `<span class="pill pill-warn">Stopped</span>` : `<span class="pill pill-ok">Active</span>`);
      const toggleBtn = !o.expired
        ? `<button class="btn btn-ghost btn-sm" onclick="toggleOrder(${o.id})">${o.status === 'active' ? 'Stop' : 'Start'}</button>`
        : '';
      return `
        <div class="order-row">
          <div class="order-row-top">
            <div><strong>${esc(o.product_name)}</strong> <span style="color:var(--muted);font-size:12px">· ${esc(o.plan.toUpperCase())} · ₹${Number(o.amount).toFixed(2)}</span></div>
            ${pill}
          </div>
          <div class="mono" style="font-size:12px;color:var(--accent-bright);word-break:break-all">${esc(o.api_key)}</div>
          <div class="progress-bar"><div class="progress-fill" style="width:${pct}%"></div></div>
          <div style="display:flex;justify-content:space-between;font-size:11.5px;color:var(--muted);flex-wrap:wrap;gap:6px;margin-bottom:8px">
            <span>Usage: ${used} / ${lim} requests</span>
            <span>Expires: ${esc(o.expires_human)}</span>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button class="btn btn-soft btn-sm" onclick="copyText('${esc(o.api_key)}')">Copy Key</button>
            ${o.endpoint_urls && o.endpoint_urls[0] ? `<button class="btn btn-ghost btn-sm" onclick="copyText('${esc(o.endpoint_urls[0])}')">Copy URL</button>` : ''}
            ${toggleBtn}
          </div>
        </div>`;
    }).join('');
  }

  const tp = document.getElementById('accTxnsPane');
  if (!d.txns.length) {
    tp.innerHTML = `<div class="empty-state">No wallet transactions yet.</div>`;
  } else {
    tp.innerHTML = d.txns.map(t => {
      const sign = t.type === 'add' ? '+' : '-';
      const col = t.type === 'add' ? '#34d399' : '#fda4af';
      return `
        <div class="order-row" style="display:flex;justify-content:space-between;align-items:center;gap:12px">
          <div>
            <div style="font-weight:600;font-size:13.5px">${esc(t.description)}</div>
            <div style="font-size:11.5px;color:var(--muted)">${esc((t.created_at || '').slice(0, 16).replace('T', ' '))} · ${esc(t.status)}</div>
          </div>
          <div class="mono" style="font-weight:700;color:${col}">${sign}₹${Number(t.amount).toFixed(2)}</div>
        </div>`;
    }).join('');
  }
}
async function toggleOrder(oid) {
  const r = await fetch(`/web/api/orders/${oid}/toggle`, { method: 'POST', credentials: 'same-origin' });
  const d = await r.json();
  if (!d.ok) { toast(d.error || 'Failed', 'err'); return; }
  toast(`API key ${d.status === 'active' ? 'resumed' : 'stopped'}`);
  await loadAccountData();
}

loadCatalog();
</script>
</body>
</html>"""


# ============================================================
#              HTML 2: LIVE /api STATUS & DIRECTORY
# ============================================================
API_STATUS_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SHAYAN_EXPLORER · Live /api Status</title>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600&family=Plus+Jakarta+Sans:wght@700;800&display=swap" rel="stylesheet">
<style>
:root{--bg:#070a0f;--surface:#0e141f;--surface-2:#141c2b;--border:rgba(148,163,184,0.14);
  --text:#f1f5f9;--muted:#8494aa;--accent:#38bdf8;--ok:#34d399;--ok-bg:rgba(16,185,129,0.12);
  --warn:#fbbf24;--warn-bg:rgba(245,158,11,0.12);--err:#fb7185;--err-bg:rgba(244,63,94,0.12)}
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:'Inter',system-ui,sans-serif;background:var(--bg);color:var(--text);line-height:1.5;min-height:100vh}
.mono{font-family:'JetBrains Mono',monospace}
.wrap{max-width:1180px;margin:0 auto;padding:28px 20px 60px}
.top{display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap;padding-bottom:20px;border-bottom:1px solid var(--border);margin-bottom:26px}
.brand{display:flex;align-items:center;gap:10px;text-decoration:none;color:var(--text)}
.mark{width:34px;height:34px;border-radius:9px;background:#0ea5e9;color:#041524;display:grid;place-items:center;font-weight:800;font-size:13px}
.links{display:flex;gap:8px;flex-wrap:wrap}
.btn{padding:8px 14px;border-radius:9px;border:1px solid var(--border);background:var(--surface);color:var(--text);text-decoration:none;font-size:13px;font-weight:600;cursor:pointer}
.btn:hover{border-color:rgba(148,163,184,0.35)}
.btn-p{background:#0ea5e9;color:#041524;border-color:#0ea5e9}
h1{font-family:'Plus Jakarta Sans',sans-serif;font-size:28px;font-weight:800;margin-bottom:6px}
.sub{color:var(--muted);font-size:14px;margin-bottom:20px}
.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-bottom:22px}
.stat{background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:18px}
.stat .v{font-size:28px;font-weight:800;font-family:'Plus Jakarta Sans',sans-serif}
.stat .l{font-size:12px;color:var(--muted);margin-top:2px}
.banner{display:none;background:var(--warn-bg);color:#fde68a;border:1px solid rgba(245,158,11,0.3);padding:12px 16px;border-radius:10px;margin-bottom:18px;font-size:13.5px;font-weight:600}
.banner.show{display:block}
.controls{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:16px}
.controls input{flex:1;min-width:220px;padding:10px 14px;border-radius:9px;background:var(--surface);border:1px solid var(--border);color:var(--text);font-size:13.5px;outline:none}
.filt{padding:8px 13px;border-radius:9px;border:1px solid var(--border);background:var(--surface);color:var(--muted);font-size:12.5px;font-weight:600;cursor:pointer}
.filt.active{background:var(--surface-2);color:var(--text);border-color:rgba(56,189,248,0.4)}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:14px}
.card{background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:16px;display:flex;flex-direction:column;gap:8px}
.card-top{display:flex;justify-content:space-between;align-items:flex-start;gap:10px}
.pill{padding:3px 9px;border-radius:999px;font-size:10.5px;font-weight:700;text-transform:uppercase;white-space:nowrap}
.pill-ok{background:var(--ok-bg);color:var(--ok)}
.pill-warn{background:var(--warn-bg);color:var(--warn)}
.pill-err{background:var(--err-bg);color:var(--err)}
.url{font-size:11.5px;color:var(--accent);word-break:break-all;background:#080d14;padding:8px 10px;border-radius:8px}
@media(max-width:700px){.stats{grid-template-columns:repeat(2,1fr)}}
</style>
</head>
<body>
<div class="wrap">
  <div class="top">
    <a class="brand" href="/"><div class="mark">SE</div><strong>SHAYAN_EXPLORER · /api</strong></a>
    <div class="links">
      <a class="btn btn-p" href="/">Open Shop</a>
      <a class="btn" href="/#errors">Error Codes</a>
      <a class="btn" href="/api?format=json" target="_blank">JSON Feed</a>
      <a class="btn" href="/api/admin">Admin Panel</a>
    </div>
  </div>
  <h1>Live API Status &amp; Endpoint Directory</h1>
  <p class="sub">Real-time operational status for every API endpoint. Toggle maintenance in Admin Panel and changes reflect instantly here.</p>
  <div class="banner" id="gBanner">Global Maintenance Mode is currently ON. All API endpoints return HTTP 503.</div>
  <div class="stats">
    <div class="stat"><div class="v" id="sTot">—</div><div class="l">Total Endpoints</div></div>
    <div class="stat"><div class="v" style="color:var(--ok)" id="sOk">—</div><div class="l">Operational</div></div>
    <div class="stat"><div class="v" style="color:var(--warn)" id="sMaint">—</div><div class="l">Under Maintenance</div></div>
    <div class="stat"><div class="v" style="color:var(--err)" id="sOff">—</div><div class="l">Disabled</div></div>
  </div>
  <div class="controls">
    <input id="q" placeholder="Filter by endpoint, name, or category..." oninput="draw()">
    <button class="filt active" data-f="all" onclick="setF('all')">All</button>
    <button class="filt" data-f="operational" onclick="setF('operational')">Operational</button>
    <button class="filt" data-f="maintenance" onclick="setF('maintenance')">Maintenance</button>
  </div>
  <div class="grid" id="grid"></div>
</div>
<script>
let DATA = [], FILT = 'all';
const esc = s => String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function setF(f){ FILT = f; document.querySelectorAll('.filt').forEach(b=>b.classList.toggle('active', b.dataset.f===f)); draw(); }
async function load(){
  const r = await fetch('/web/api/catalog');
  const d = await r.json();
  if(!d.ok) return;
  DATA = d.items || [];
  document.getElementById('sTot').textContent = d.summary.total;
  document.getElementById('sOk').textContent = d.summary.operational;
  document.getElementById('sMaint').textContent = d.summary.maintenance;
  document.getElementById('sOff').textContent = d.summary.disabled;
  document.getElementById('gBanner').classList.toggle('show', !!d.global_maintenance);
  draw();
}
function draw(){
  const q = (document.getElementById('q').value||'').toLowerCase().trim();
  const list = DATA.filter(x => {
    if(FILT==='operational' && x.state!=='operational') return false;
    if(FILT==='maintenance' && x.state!=='maintenance') return false;
    if(q && !`${x.name} ${x.endpoint_id} ${x.category}`.toLowerCase().includes(q)) return false;
    return true;
  });
  document.getElementById('grid').innerHTML = list.map(x => {
    const p = x.state==='operational' ? '<span class="pill pill-ok">Operational</span>'
      : x.state==='maintenance' ? '<span class="pill pill-warn">Maintenance</span>'
      : '<span class="pill pill-err">Disabled</span>';
    return `<div class="card">
      <div class="card-top">
        <div><strong>${esc(x.emoji)} ${esc(x.name)}</strong><div style="font-size:12px;color:var(--muted)">${esc(x.category)}</div></div>
        ${p}
      </div>
      <div class="url mono">${esc(x.sample_url)}</div>
      <div style="font-size:11.5px;color:var(--muted)">Params: ${x.params.map(pr=>`<code class="mono">${esc(pr)}</code>`).join(', ') || 'none'}</div>
    </div>`;
  }).join('');
}
load();
</script>
</body>
</html>"""


# ============================================================
#              HTML 3: LOGIN & ADMIN PANEL (/admin & /api/admin)
# ============================================================
LOGIN_HTML = r"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>SHAYAN_EXPLORER · Admin Login</title>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;800;900&display=swap" rel="stylesheet">
<style>
body{display:flex;align-items:center;justify-content:center;min-height:100vh;padding:20px;
  font-family:'Inter',sans-serif;color:#e6f0ff;
  background:radial-gradient(900px 550px at 50% -10%,rgba(14,165,233,.16),transparent 60%),#070a0f;margin:0}
.wrap{width:100%;max-width:420px}
.card{background:#0e141f;border:1px solid rgba(148,163,184,.18);border-radius:18px;padding:34px 28px;
  box-shadow:0 30px 80px -30px rgba(0,0,0,.8)}
.logo{width:56px;height:56px;margin:0 auto 16px;border-radius:14px;display:grid;place-items:center;
  font-weight:900;font-size:20px;color:#041524;background:#0ea5e9}
h1{font-size:20px;text-align:center;letter-spacing:1.8px;font-weight:800;color:#f1f5f9}
.sub{text-align:center;color:#8494aa;font-size:11px;letter-spacing:2px;margin:6px 0 26px;font-weight:600}
label{display:block;font-size:11px;letter-spacing:1px;color:#cbd5e1;margin:14px 0 6px;text-transform:uppercase;font-weight:600}
input{width:100%;padding:12px 13px;border-radius:10px;background:#070a0f;
  border:1px solid rgba(148,163,184,.2);color:#f1f5f9;font-size:14px;outline:none;font-family:inherit;box-sizing:border-box}
input:focus{border-color:#0ea5e9}
button{width:100%;margin-top:22px;padding:13px;border:0;border-radius:10px;cursor:pointer;
  font-weight:700;letter-spacing:1px;font-size:13px;color:#041524;font-family:inherit;background:#0ea5e9}
button:hover{background:#38bdf8}
.err{background:rgba(244,63,94,.14);border:1px solid rgba(244,63,94,.4);color:#fecdd3;
  padding:11px 13px;border-radius:9px;font-size:12.5px;margin-bottom:10px;text-align:center;font-weight:500}
.foot{margin-top:20px;text-align:center;font-size:12px;color:#8494aa}
.foot a{color:#38bdf8;text-decoration:none;font-weight:600}
</style></head><body>
<div class="wrap"><div class="card">
  <div class="logo">SE</div>
  <h1>SHAYAN_EXPLORER</h1>
  <div class="sub">ADMIN CONTROL PANEL</div>
  <div class="err" id="errBox" style="__ERR_STYLE__">__ERR__</div>
  <form onsubmit="return doLogin(event)" autocomplete="off">
    <label>Username</label><input name="username" id="uName" required autofocus>
    <label>Password</label><input name="password" id="pWord" type="password" required>
    <button type="submit">SIGN IN TO ADMIN</button>
  </form>
  <div class="foot"><a href="/">← Back to Public API Shop</a></div>
</div></div>
<script>
async function doLogin(e){
  e.preventDefault();
  const err = document.getElementById('errBox'); err.style.display = 'none';
  try {
    const r = await fetch('/admin/login', {method:'POST', credentials:'same-origin',
      headers:{'Content-Type':'application/json','Accept':'application/json'},
      body: JSON.stringify({username: document.getElementById('uName').value.trim(),
        password: document.getElementById('pWord').value})});
    const d = await r.json();
    if(d.ok){ location.href = location.pathname.startsWith('/api/admin') ? '/api/admin' : '/admin'; }
    else { err.textContent = d.error || 'Login failed'; err.style.display = 'block'; }
  } catch(e){ err.textContent = 'Network error'; err.style.display = 'block'; }
  return false;
}
</script></body></html>"""


DASH_HTML = r"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>SHAYAN_EXPLORER · Control</title>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800;900&family=JetBrains+Mono:wght@400;700&display=swap" rel="stylesheet">
<style>
:root{--bg:#070a0f;--line:rgba(148,163,184,.16);--cyan:#38bdf8;--accent:#0ea5e9;--green:#10b981;--red:#f43f5e;--amber:#f59e0b;
  --txt:#f1f5f9;--mut:#8494aa;--surf:#0e141f;--r:14px}
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:100%;overflow-x:hidden}
body{font-family:'Inter',system-ui,sans-serif;color:var(--txt);background:var(--bg)}
.app{position:relative;z-index:2;display:flex;min-height:100vh;width:100%}
.sidebar{width:240px;flex:0 0 240px;padding:18px 12px;display:flex;flex-direction:column;gap:4px;
  background:#0a0f18;border-right:1px solid var(--line);position:sticky;top:0;height:100vh;overflow-y:auto;z-index:60}
.side-head{display:flex;gap:10px;align-items:center;padding:6px 6px 14px;border-bottom:1px solid var(--line);margin-bottom:10px}
.logo{width:38px;height:38px;border-radius:10px;display:grid;place-items:center;font-weight:900;font-size:13px;
  color:#041524;background:var(--accent)}
.side-title{font-size:12px;font-weight:800;letter-spacing:1.2px}
.side-sub{font-size:9px;letter-spacing:1.5px;color:var(--mut);margin-top:2px;font-weight:600}
.nav-item{display:flex;align-items:center;gap:10px;width:100%;padding:10px 12px;border-radius:10px;
  background:transparent;border:1px solid transparent;color:var(--mut);font-size:12.5px;font-weight:600;
  cursor:pointer;text-align:left;transition:.18s;font-family:inherit}
.nav-item span{width:18px;text-align:center;font-size:13px}
.nav-item:hover{background:rgba(148,163,184,.08);color:var(--txt)}
.nav-item.active{background:rgba(14,165,233,.14);color:#e0f2fe;border-color:rgba(56,189,248,.3)}
.side-foot{margin-top:auto;padding-top:12px;border-top:1px solid var(--line);display:flex;flex-direction:column;gap:8px}
.main{flex:1;min-width:0;width:100%;display:flex;flex-direction:column;overflow-x:hidden}
.topbar{display:flex;align-items:center;gap:10px;padding:12px 18px;position:sticky;top:0;z-index:50;
  background:rgba(7,10,15,.88);backdrop-filter:blur(12px);border-bottom:1px solid var(--line)}
.icon-btn{width:38px;height:38px;border-radius:9px;border:1px solid var(--line);
  background:var(--surf);color:var(--cyan);font-size:17px;cursor:pointer;display:none;place-items:center;flex:0 0 38px}
.top-brand{font-size:13px;font-weight:800;letter-spacing:1.2px}
.top-brand small{display:block;font-size:9px;letter-spacing:1.6px;color:var(--mut);font-weight:600;margin-top:2px}
.top-spacer{flex:1}
.chip{font-size:10px;letter-spacing:1px;padding:6px 11px;border-radius:999px;
  border:1px solid rgba(16,185,129,.4);color:#34d399;background:rgba(16,185,129,.1);font-weight:700;white-space:nowrap}
.chip.maint{border-color:rgba(245,158,11,.5);color:#fbbf24;background:rgba(245,158,11,.12)}
.content{padding:18px;flex:1;width:100%;max-width:100%;overflow-x:hidden}
.view{display:none;animation:fadeIn .25s}
.view.active{display:block}
@keyframes fadeIn{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
.grid{display:grid;gap:12px}
.g4{grid-template-columns:repeat(4,1fr)}
.card{background:var(--surf);border:1px solid var(--line);border-radius:var(--r);padding:16px;min-width:0}
.card h3{margin:0 0 6px;font-size:10px;letter-spacing:1.4px;color:var(--mut);font-weight:700;text-transform:uppercase}
.card .big{font-size:26px;font-weight:800;color:var(--txt);line-height:1.1}
.card .sub{font-size:11px;color:var(--mut);margin-top:6px}
.panel{background:var(--surf);border:1px solid var(--line);border-radius:var(--r);padding:16px;margin-top:16px;width:100%}
.panel-head{display:flex;align-items:center;gap:10px;margin-bottom:14px;flex-wrap:wrap}
.panel-head h2{margin:0;font-size:12px;letter-spacing:1.4px;font-weight:800}
.panel-head .spacer{flex:1}
.btn{padding:8px 14px;border-radius:9px;border:1px solid rgba(56,189,248,.35);
  background:rgba(14,165,233,.18);color:#e0f2fe;font-size:11.5px;font-weight:700;cursor:pointer;
  transition:.15s;font-family:inherit;white-space:nowrap;text-decoration:none;display:inline-flex;align-items:center;justify-content:center}
.btn:hover{background:rgba(14,165,233,.28)}
.btn:disabled{opacity:.5;cursor:not-allowed}
.btn.ghost{background:transparent;border-color:var(--line);color:var(--mut)}
.btn.ghost:hover{color:#fff;border-color:rgba(148,163,184,.4)}
.btn.red{border-color:rgba(244,63,94,.45);background:rgba(244,63,94,.12);color:#fecdd3}
.btn.green{border-color:rgba(16,185,129,.45);background:rgba(16,185,129,.12);color:#a7f3d0}
.btn.amber{border-color:rgba(245,158,11,.45);background:rgba(245,158,11,.12);color:#fde68a}
.btn.sm{padding:5px 9px;font-size:10px;border-radius:7px}
input,select,textarea{width:100%;padding:10px 12px;border-radius:9px;background:#070a0f;
  border:1px solid rgba(148,163,184,.2);color:var(--txt);font-size:12.5px;outline:none;font-family:inherit}
input:focus,select:focus{border-color:var(--accent)}
.search{max-width:220px}
label.fl{display:block;font-size:10px;letter-spacing:1.2px;color:var(--mut);margin:12px 0 6px;text-transform:uppercase;font-weight:700}
.tbl-wrap{width:100%;overflow-x:auto;border-radius:11px;border:1px solid var(--line)}
table{width:100%;border-collapse:collapse;font-size:12px;min-width:720px}
th{text-align:left;padding:10px 9px;font-size:9.5px;letter-spacing:1.1px;color:var(--mut);
  text-transform:uppercase;background:#0a0f18;border-bottom:1px solid var(--line);white-space:nowrap;font-weight:700}
td{padding:10px 9px;border-bottom:1px solid rgba(148,163,184,.08);vertical-align:middle}
tr:hover td{background:rgba(148,163,184,.04)}
.mono{font-family:'JetBrains Mono',monospace;font-size:11px;color:#7dd3fc;word-break:break-all}
.badge{display:inline-block;padding:3px 8px;border-radius:999px;font-size:9.5px;font-weight:700;text-transform:uppercase;white-space:nowrap}
.b-active{background:rgba(16,185,129,.14);color:#34d399}
.b-susp,.b-pending,.b-maint{background:rgba(245,158,11,.14);color:#fbbf24}
.b-exp{background:rgba(244,63,94,.14);color:#fb7185}
.b-web{background:rgba(14,165,233,.16);color:#38bdf8}
.b-tg{background:rgba(148,163,184,.16);color:#cbd5e1}
.acts{display:flex;gap:5px;flex-wrap:wrap}
.modal{position:fixed;inset:0;z-index:200;display:none;align-items:center;justify-content:center;
  padding:12px;background:rgba(3,6,12,.82);backdrop-filter:blur(6px)}
.modal.show{display:flex}
.modal-box{width:100%;max-width:600px;max-height:92vh;overflow-y:auto;border-radius:16px;padding:20px;
  background:#0e141f;border:1px solid rgba(148,163,184,.24)}
.modal-box h2{margin:0 0 6px;font-size:15px}
.row2{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.toolgrid{display:grid;grid-template-columns:repeat(2,1fr);gap:6px;max-height:210px;
  overflow-y:auto;padding:8px;border-radius:10px;background:#070a0f;border:1px solid var(--line)}
.tool-item{display:flex;align-items:center;gap:6px;padding:6px 7px;border-radius:7px;cursor:pointer;
  font-size:11px;color:var(--mut)}
.tool-item input{width:14px;height:14px;accent-color:#0ea5e9;flex:0 0 14px}
.quick{display:flex;gap:6px;flex-wrap:wrap;margin-top:8px}
.empty{padding:26px;text-align:center;color:var(--mut);font-size:12px}
#toasts{position:fixed;top:14px;right:14px;z-index:999;display:flex;flex-direction:column;gap:8px}
.toast{padding:11px 14px;border-radius:10px;font-size:12px;font-weight:600;
  background:#141c2b;border:1px solid var(--line);color:#f1f5f9}
.toast.ok{border-color:rgba(16,185,129,.45);color:#a7f3d0}
.toast.err{border-color:rgba(244,63,94,.45);color:#fecdd3}
.toggle{position:relative;display:inline-block;width:46px;height:24px}
.toggle input{display:none}
.toggle .slider{position:absolute;inset:0;border-radius:24px;background:rgba(148,163,184,.25);transition:.2s;cursor:pointer}
.toggle .slider:before{content:"";position:absolute;width:18px;height:18px;border-radius:50%;background:#fff;top:3px;left:3px;transition:.2s}
.toggle input:checked + .slider{background:var(--amber)}
.toggle input:checked + .slider:before{transform:translateX(22px)}
.diag-box{background:#070a0f;border:1px solid var(--line);border-radius:10px;padding:12px;margin-top:10px;font-size:12px;line-height:1.7}
.overlay{position:fixed;inset:0;background:rgba(3,6,12,.7);z-index:55;display:none}
.overlay.show{display:block}
@media(max-width:1024px){.g4{grid-template-columns:repeat(2,1fr)}}
@media(max-width:900px){
  .sidebar{position:fixed;left:0;top:0;height:100vh;transform:translateX(-105%);transition:transform .25s}
  .sidebar.open{transform:translateX(0)}
  .icon-btn{display:grid}
  .search{max-width:100%;width:100%}
  .chip{display:none}
}
@media(max-width:600px){.row2,.toolgrid{grid-template-columns:1fr}}
</style></head><body>
<div id="toasts"></div>
<div class="app">
  <aside class="sidebar" id="sidebar">
    <div class="side-head">
      <div class="logo">SE</div>
      <div><div class="side-title">SHAYAN_EXPLORER</div><div class="side-sub">ADMIN CONSOLE</div></div>
    </div>
    <button class="nav-item active" data-view="overview"><span>◈</span> Overview</button>
    <button class="nav-item" data-view="keys"><span>🔑</span> API Keys</button>
    <button class="nav-item" data-view="products"><span>📦</span> Products &amp; Maint</button>
    <button class="nav-item" data-view="users"><span>👥</span> Customers (TG+Web)</button>
    <button class="nav-item" data-view="orders"><span>🛒</span> Orders</button>
    <button class="nav-item" data-view="resellers"><span>💼</span> Resellers</button>
    <button class="nav-item" data-view="tutorials"><span>🎬</span> Tutorials</button>
    <button class="nav-item" data-view="logs"><span>▤</span> Logs</button>
    <button class="nav-item" data-view="docs"><span>❰❱</span> API Docs</button>
    <button class="nav-item" data-view="settings"><span>⚙️</span> Bot &amp; Settings</button>
    <div class="side-foot">
      <a class="btn ghost sm" href="/" target="_blank">🌐 Open Public Shop</a>
      <a class="btn ghost sm" href="/api" target="_blank">📡 Live /api Status</a>
      <a class="btn red sm" href="/admin/logout">Logout</a>
    </div>
  </aside>
  <div class="overlay" id="overlay"></div>
  <div class="main">
    <header class="topbar">
      <button class="icon-btn" id="menuBtn">☰</button>
      <div class="top-brand">CONTROL CENTER<small>SHAYAN_EXPLORER · /admin &amp; /api/admin</small></div>
      <div class="top-spacer"></div>
      <div class="chip" id="statusChip">● ONLINE</div>
    </header>
    <div class="content">
      <section class="view active" id="view-overview">
        <div class="grid g4">
          <div class="card"><h3>Total Customers</h3><div class="big" id="s-users">—</div><div class="sub" id="s-users-sub">&nbsp;</div></div>
          <div class="card"><h3>Total Orders</h3><div class="big" id="s-orders">—</div><div class="sub" id="s-orders-sub">&nbsp;</div></div>
          <div class="card"><h3>Total Revenue</h3><div class="big" id="s-revenue">—</div><div class="sub" id="s-revenue-sub">&nbsp;</div></div>
          <div class="card"><h3>Wallet Deposits</h3><div class="big" id="s-wallet">—</div><div class="sub">lifetime</div></div>
        </div>
        <div class="grid g4" style="margin-top:12px">
          <div class="card"><h3>Total Keys</h3><div class="big" id="s-keys">—</div><div class="sub" id="s-keys-sub">&nbsp;</div></div>
          <div class="card"><h3>Active Keys</h3><div class="big" id="s-active">—</div><div class="sub">usable now</div></div>
          <div class="card"><h3>Resellers</h3><div class="big" id="s-resellers">—</div><div class="sub">TG + Web active</div></div>
          <div class="card"><h3>Today Revenue</h3><div class="big" id="s-today-rev">—</div><div class="sub" id="s-today-orders">&nbsp;</div></div>
        </div>
        <div class="panel">
          <div class="panel-head"><h2>QUICK ACTIONS</h2><div class="spacer"></div>
            <button class="btn ghost sm" onclick="loadOverview()">REFRESH</button></div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button class="btn" onclick="showView('products')">📦 Manage Maintenance</button>
            <button class="btn ghost" onclick="showView('settings')">🤖 Bot Diagnostics</button>
            <button class="btn ghost" onclick="showView('users')">👥 Customers</button>
            <button class="btn ghost" onclick="showView('orders')">🛒 Orders</button>
            <a class="btn ghost" href="/" target="_blank">🌐 Public Shop (/)</a>
            <a class="btn ghost" href="/api" target="_blank">📡 Status (/api)</a>
          </div>
        </div>
      </section>

      <section class="view" id="view-keys">
        <div class="panel" style="margin-top:0">
          <div class="panel-head"><h2>API KEYS</h2><div class="spacer"></div>
            <input class="search" id="keySearch" placeholder="Search key / name..." oninput="loadKeys()">
            <button class="btn" onclick="openKeyModal()">+ GENERATE KEY</button></div>
          <div class="tbl-wrap"><table>
            <thead><tr><th>Key</th><th>Name</th><th>By</th><th>Tools</th><th>Expiry</th><th>Used/Limit</th><th>Status</th><th>Actions</th></tr></thead>
            <tbody id="keysBody"><tr><td colspan="8" class="empty">Loading…</td></tr></tbody>
          </table></div>
        </div>
      </section>

      <section class="view" id="view-products">
        <div class="panel" style="margin-top:0">
          <div class="panel-head"><h2>API PRODUCTS &amp; MAINTENANCE CONTROL</h2><div class="spacer"></div>
            <button class="btn amber" onclick="applyDefaultPrices(this)">APPLY ALL PRICES</button>
            <button class="btn" onclick="openProductModal()">+ ADD PRODUCT</button></div>
          <p style="font-size:11.5px;color:var(--mut);margin-bottom:12px">Toggling <b>MAINT</b> updates the public shop (<b>/</b>), the live status page (<b>/api</b>), the Telegram bot, and returns HTTP <b>503</b> for that exact endpoint.</p>
          <div class="tbl-wrap"><table>
            <thead><tr><th>ID</th><th>Name</th><th>Endpoint</th><th>1D</th><th>1W</th><th>1M</th><th>3M</th><th>LT</th><th>Status</th><th>Maint</th><th>Actions</th></tr></thead>
            <tbody id="productsBody"><tr><td colspan="11" class="empty">Loading…</td></tr></tbody>
          </table></div>
        </div>
      </section>

      <section class="view" id="view-users">
        <div class="panel" style="margin-top:0">
          <div class="panel-head"><h2>CUSTOMERS (WEB + TELEGRAM)</h2><div class="spacer"></div>
            <input class="search" id="userSearch" placeholder="Search..." oninput="loadUsers()">
            <button class="btn ghost" onclick="loadUsers()">REFRESH</button></div>
          <div class="tbl-wrap"><table>
            <thead><tr><th>Source</th><th>ID</th><th>Username</th><th>Info</th><th>Wallet</th><th>Reseller</th><th>Joined</th><th>Actions</th></tr></thead>
            <tbody id="usersBody"><tr><td colspan="8" class="empty">Loading…</td></tr></tbody>
          </table></div>
        </div>
      </section>

      <section class="view" id="view-orders">
        <div class="panel" style="margin-top:0">
          <div class="panel-head"><h2>ORDERS</h2><div class="spacer"></div>
            <input class="search" id="orderSearch" placeholder="Search..." oninput="loadOrders()">
            <button class="btn ghost" onclick="loadOrders()">REFRESH</button></div>
          <div class="tbl-wrap"><table>
            <thead><tr><th>ID</th><th>Source</th><th>User</th><th>Product</th><th>Plan</th><th>Amount</th><th>Key</th><th>Date</th></tr></thead>
            <tbody id="ordersBody"><tr><td colspan="8" class="empty">Loading…</td></tr></tbody>
          </table></div>
        </div>
      </section>

      <section class="view" id="view-resellers">
        <div class="panel" style="margin-top:0">
          <div class="panel-head"><h2>RESELLERS (1 MONTH AUTO)</h2><div class="spacer"></div>
            <button class="btn ghost" onclick="loadResellers()">REFRESH</button></div>
          <div class="tbl-wrap"><table>
            <thead><tr><th>Source</th><th>ID</th><th>Username</th><th>Wallet</th><th>Status</th><th>Expires</th><th>Actions</th></tr></thead>
            <tbody id="resellersBody"><tr><td colspan="7" class="empty">Loading…</td></tr></tbody>
          </table></div>
        </div>
      </section>

      <section class="view" id="view-tutorials">
        <div class="panel" style="margin-top:0">
          <div class="panel-head"><h2>TUTORIALS</h2><div class="spacer"></div>
            <button class="btn ghost" onclick="loadTutorials()">REFRESH</button></div>
          <p style="font-size:11.5px;color:var(--mut);margin-bottom:12px">Send a video message to the bot from admin chat to auto-upload.</p>
          <div id="tutorialsBody"><div class="empty">Loading…</div></div>
        </div>
      </section>

      <section class="view" id="view-logs">
        <div class="panel" style="margin-top:0">
          <div class="panel-head"><h2>REQUEST LOGS</h2><div class="spacer"></div>
            <input class="search" id="logSearch" placeholder="Search..." oninput="loadLogs()">
            <button class="btn ghost" onclick="loadLogs()">REFRESH</button></div>
          <div class="tbl-wrap"><table>
            <thead><tr><th>Time</th><th>Key</th><th>Tool</th><th>Query</th><th>IP</th><th>Status</th></tr></thead>
            <tbody id="logsBody"><tr><td colspan="6" class="empty">Loading…</td></tr></tbody>
          </table></div>
        </div>
      </section>

      <section class="view" id="view-docs">
        <div class="panel" style="margin-top:0">
          <div class="panel-head"><h2>API DOCS</h2><div class="spacer"></div>
            <button class="btn ghost sm" onclick="copyText(location.origin+'/api')">COPY BASE URL</button></div>
          <p style="font-size:11.5px;color:var(--mut);margin-bottom:12px">Base: <span class="mono" id="baseUrl"></span></p>
          <div id="docsList"></div>
        </div>
      </section>

      <section class="view" id="view-settings">
        <div class="panel" style="margin-top:0">
          <div class="panel-head"><h2>BOT &amp; GATEWAY SETTINGS</h2></div>
          <div style="padding:12px;border-radius:10px;background:#070a0f;border:1px solid var(--line);margin-bottom:14px;display:flex;align-items:center;gap:12px">
            <div><b style="color:#fbbf24">GLOBAL MAINTENANCE MODE</b><br>
              <span style="font-size:11px;color:var(--mut)">Blocks all /api calls (503) and shows maintenance banner on / and /api</span></div>
            <div style="flex:1"></div>
            <label class="toggle"><input type="checkbox" id="maintToggle" onchange="toggleMaintenance()"><span class="slider"></span></label>
          </div>
          <label class="fl">BOT TOKEN (from @BotFather)</label>
          <div style="display:flex;gap:8px"><input id="tgToken" placeholder="123456:ABC..." type="password">
            <button class="btn" onclick="saveTgToken(this)">SAVE &amp; VERIFY</button></div>
          <div id="tgTokenStatus" style="font-size:11px;color:var(--mut);margin-top:5px">&nbsp;</div>
          <label class="fl">ADMIN CHAT ID</label>
          <div style="display:flex;gap:8px"><input id="tgChat" placeholder="123456789">
            <button class="btn" onclick="saveTgChat(this)">SAVE</button></div>
          <label class="fl">CHANNEL ID</label>
          <div style="display:flex;gap:8px"><input id="tgChannel" placeholder="-100123...">
            <button class="btn" onclick="saveTgChannel(this)">SAVE</button></div>
          <label class="fl">SUPPORT USERNAME</label>
          <div style="display:flex;gap:8px"><input id="supportUser" placeholder="asgardx5">
            <button class="btn" onclick="saveSupport(this)">SAVE</button></div>
          <label class="fl">RESELLER PRICE (₹ / Month)</label>
          <div style="display:flex;gap:8px"><input id="resellerPrice" type="number" value="149">
            <button class="btn" onclick="saveResellerPrice(this)">SAVE</button></div>
          <label class="fl">PUBLIC BASE URL</label>
          <div style="display:flex;gap:8px"><input id="publicUrl" placeholder="https://asgard-x5.up.railway.app">
            <button class="btn" onclick="savePublicUrl(this)">SAVE</button></div>
          <hr style="margin:18px 0;border:0;border-top:1px solid var(--line)">
          <h3 style="font-size:11.5px;letter-spacing:1.4px;margin-bottom:8px;color:var(--cyan)">FAMPAY GATEWAY</h3>
          <label class="fl">FAMPAY API KEY</label>
          <div style="display:flex;gap:8px">
            <input id="fpApiKey" placeholder="fam_..." type="text">
            <button class="btn green" onclick="saveFamPay(this)">SAVE FAMPAY</button>
          </div>
          <hr style="margin:18px 0;border:0;border-top:1px solid var(--line)">
          <h3 style="font-size:11.5px;letter-spacing:1.4px;margin-bottom:10px;color:var(--cyan)">TELEGRAM BOT CONTROL &amp; DIAGNOSTICS</h3>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button class="btn green" onclick="installBot(this)">▶ START / RESTART POLLER</button>
            <button class="btn ghost" onclick="testBot(this)">SEND TEST MSG</button>
            <button class="btn ghost" onclick="showTgStatus()">REFRESH DIAGNOSTICS</button>
          </div>
          <div class="diag-box mono" id="botDiag">Click Refresh Diagnostics to inspect live bot status.</div>
        </div>
      </section>
    </div>
  </div>
</div>

<!-- MODALS -->
<div class="modal" id="keyModal"><div class="modal-box">
  <h2 id="modalTitle">GENERATE KEY</h2>
  <label class="fl">API Key</label>
  <div style="display:flex;gap:8px"><input id="kKey" placeholder="Leave empty for auto (FT-...)"><button class="btn ghost" onclick="randomKey()">🎲</button></div>
  <label class="fl">Key Name</label><input id="kName" placeholder="e.g. Shayan">
  <label class="fl">Owner / "By" Name</label><input id="kByName" placeholder="e.g. @asgardx5">
  <div class="row2">
    <div><label class="fl">Req Limit (0=unlimited)</label><input id="kLimit" type="number" value="5000"></div>
    <div><label class="fl">Price ₹</label><input id="kPrice" type="number" value="0"></div>
  </div>
  <label class="fl">Expiry</label><input id="kExpiry" type="datetime-local">
  <div class="quick">
    <button class="btn ghost sm" onclick="setExpiry(3600000)">+1h</button>
    <button class="btn ghost sm" onclick="setExpiry(86400000)">+1d</button>
    <button class="btn ghost sm" onclick="setExpiry(604800000)">+7d</button>
    <button class="btn ghost sm" onclick="setExpiry(2592000000)">+30d</button>
  </div>
  <label class="fl" style="display:flex;align-items:center;gap:10px">
    <span id="toolsCountLabel">Allowed Tools</span>
    <button class="btn ghost sm" type="button" onclick="toggleAllTools()" id="selAllBtn">SELECT ALL</button>
  </label>
  <div class="toolgrid" id="toolGrid"></div>
  <label class="fl">Note</label><input id="kNote">
  <div style="display:flex;gap:10px;margin-top:16px">
    <button class="btn" style="flex:1" id="saveKeyBtn" onclick="saveKey()">SAVE KEY</button>
    <button class="btn ghost" onclick="closeModal('keyModal')">CANCEL</button>
  </div>
</div></div>

<div class="modal" id="productModal"><div class="modal-box">
  <h2 id="pModalTitle">ADD PRODUCT</h2>
  <label class="fl">Name</label><input id="pName">
  <label class="fl">Description</label><input id="pDesc">
  <label class="fl">Endpoints (comma tool IDs or "all")</label><input id="pEndpoints">
  <div class="row2">
    <div><label class="fl">1 Day ₹</label><input id="p1d" type="number" value="0"></div>
    <div><label class="fl">1 Week ₹</label><input id="p1w" type="number" value="0"></div>
  </div>
  <div class="row2">
    <div><label class="fl">1 Month ₹</label><input id="p1m" type="number" value="0"></div>
    <div><label class="fl">3 Months ₹</label><input id="p3m" type="number" value="0"></div>
  </div>
  <label class="fl">Lifetime ₹</label><input id="pLt" type="number" value="0">
  <label class="fl">Status</label>
  <select id="pStatus"><option value="active">Active</option><option value="inactive">Inactive</option></select>
  <div style="display:flex;gap:10px;margin-top:16px">
    <button class="btn" style="flex:1" id="saveProductBtn" onclick="saveProduct()">SAVE</button>
    <button class="btn ghost" onclick="closeModal('productModal')">CANCEL</button>
  </div>
</div></div>

<div class="modal" id="fundModal"><div class="modal-box">
  <h2>ADJUST CUSTOMER WALLET</h2>
  <input id="fSource" type="hidden" value="telegram">
  <label class="fl">User ID</label><input id="fTgId" type="number">
  <label class="fl">Amount (₹)</label><input id="fAmount" type="number" min="1">
  <label class="fl">Action</label>
  <select id="fAction"><option value="add">Add</option><option value="deduct">Remove</option></select>
  <div style="display:flex;gap:10px;margin-top:16px">
    <button class="btn" style="flex:1" onclick="submitFund(this)">SUBMIT</button>
    <button class="btn ghost" onclick="closeModal('fundModal')">CANCEL</button>
  </div>
</div></div>

<script>
const $ = s => document.querySelector(s);
const $$ = s => Array.from(document.querySelectorAll(s));
const esc = s => String(s==null?'':s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let TOTAL_TOOLS = 41;

function toast(msg, type='ok'){
  const d = document.createElement('div'); d.className = 'toast ' + type; d.textContent = msg;
  $('#toasts').appendChild(d);
  setTimeout(()=> d.remove(), 3000);
}
async function jget(url){
  const r = await fetch(url, {credentials:'same-origin'});
  if(r.status === 401){ location.replace('/admin/login'); return null; }
  return await r.json();
}
async function jsend(url, method, body, btn){
  if(btn) btn.disabled = true;
  try {
    const r = await fetch(url, {method, credentials:'same-origin', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body||{})});
    if(r.status === 401){ location.replace('/admin/login'); return null; }
    return await r.json();
  } finally { if(btn) btn.disabled = false; }
}
async function copyText(t){
  try{ await navigator.clipboard.writeText(t); toast('Copied'); }
  catch{ const ta=document.createElement('textarea'); ta.value=t; document.body.appendChild(ta); ta.select(); document.execCommand('copy'); ta.remove(); toast('Copied'); }
}

$('#menuBtn').addEventListener('click', ()=>{ $('#sidebar').classList.toggle('open'); $('#overlay').classList.toggle('show'); });
$('#overlay').addEventListener('click', ()=>{ $('#sidebar').classList.remove('open'); $('#overlay').classList.remove('show'); });
$$('.nav-item').forEach(b => b.addEventListener('click', ()=> showView(b.dataset.view)));

function showView(name){
  $$('.view').forEach(v => v.classList.toggle('active', v.id === 'view-'+name));
  $$('.nav-item').forEach(n => n.classList.toggle('active', n.dataset.view === name));
  $('#sidebar').classList.remove('open'); $('#overlay').classList.remove('show');
  ({overview:loadOverview, keys:loadKeys, products:loadProducts, users:loadUsers, orders:loadOrders,
    resellers:loadResellers, tutorials:loadTutorials, logs:loadLogs, docs:renderDocs, settings:loadSettings}[name]||(()=>{}))();
}
function closeModal(id){ $('#'+id).classList.remove('show'); }

async function loadOverview(){
  const d = await jget('/admin/api/stats');
  if(!d || !d.ok) return;
  $('#s-users').textContent = d.total_users;
  $('#s-users-sub').textContent = `${d.web_users} web · ${d.tg_users} telegram`;
  $('#s-orders').textContent = d.total_orders;
  $('#s-orders-sub').textContent = d.today_orders + ' today';
  $('#s-revenue').textContent = '₹' + (d.total_revenue||0).toFixed(2);
  $('#s-revenue-sub').textContent = '₹' + (d.today_revenue||0).toFixed(2) + ' today';
  $('#s-wallet').textContent = '₹' + (d.total_wallet_deposit||0).toFixed(2);
  $('#s-keys').textContent = d.total_keys;
  $('#s-keys-sub').textContent = d.suspended_keys + ' susp · ' + d.expired_keys + ' exp';
  $('#s-active').textContent = d.active_keys;
  $('#s-resellers').textContent = d.total_resellers;
  $('#s-today-rev').textContent = '₹' + (d.today_revenue||0).toFixed(2);
  $('#s-today-orders').textContent = d.today_orders + ' orders';
  const chip = $('#statusChip');
  chip.classList.toggle('maint', !!d.maintenance);
  chip.textContent = d.maintenance ? '● MAINTENANCE' : '● ONLINE';
}

function formatToolsCell(toolsStr){
  if(!toolsStr || toolsStr==='all') return `<span class="badge b-active">ALL (${TOTAL_TOOLS})</span>`;
  const arr = String(toolsStr).split(',').map(x=>x.trim()).filter(Boolean);
  if(arr.length>=TOTAL_TOOLS) return `<span class="badge b-active">ALL (${TOTAL_TOOLS})</span>`;
  return `<span class="badge b-active">${arr.length} APIs</span> <span style="font-size:10px;color:var(--mut)">${esc(arr.slice(0,3).join(', '))}</span>`;
}
async function loadKeys(){
  const d = await jget('/admin/api/keys?q='+encodeURIComponent($('#keySearch').value.trim()));
  if(!d || !d.ok) return;
  if(d.total_tools) TOTAL_TOOLS = d.total_tools;
  const tb = $('#keysBody');
  if(!d.keys.length){ tb.innerHTML = '<tr><td colspan="8" class="empty">No keys yet</td></tr>'; return; }
  tb.innerHTML = d.keys.map(k => {
    const b = k.expired ? '<span class="badge b-exp">EXPIRED</span>' : k.status!=='active' ? '<span class="badge b-susp">SUSP</span>' : '<span class="badge b-active">ACTIVE</span>';
    return `<tr><td><span class="mono">${esc(k.key)}</span></td><td>${esc(k.name)}</td><td>${esc(k.by_name||'—')}</td>
      <td>${formatToolsCell(k.tools)}</td><td style="font-size:10.5px">${esc(k.expires_human)}</td>
      <td>${k.req_count} / ${k.req_limit||'∞'}</td><td>${b}</td>
      <td><div class="acts">
        <button class="btn ghost sm" data-act="copy" data-key="${esc(k.key)}">COPY</button>
        <button class="btn ghost sm" data-act="edit" data-id="${k.id}">EDIT</button>
        <button class="btn amber sm" data-act="reset" data-id="${k.id}">RESET</button>
        <button class="btn green sm" data-act="toggle" data-id="${k.id}" data-status="${k.status}">${k.status==='active'?'SUSP':'UNSUSP'}</button>
        <button class="btn red sm" data-act="del" data-id="${k.id}">DEL</button>
      </div></td></tr>`;
  }).join('');
}
$('#keysBody').addEventListener('click', async e => {
  const btn = e.target.closest('button[data-act]'); if(!btn) return;
  const act = btn.dataset.act;
  if(act==='copy') return copyText(btn.dataset.key);
  if(act==='edit'){ const d=await jget('/admin/api/keys'); const k=d.keys.find(x=>String(x.id)===btn.dataset.id); if(k) openKeyModal(k); return; }
  if(act==='reset'){ if(!confirm('Reset counter?')) return; await jsend(`/admin/api/keys/${btn.dataset.id}/reset`,'POST',{},btn); toast('Reset'); loadKeys(); return; }
  if(act==='toggle'){ await jsend(`/admin/api/keys/${btn.dataset.id}`,'PATCH',{status:btn.dataset.status==='active'?'suspended':'active'},btn); toast('Updated'); loadKeys(); return; }
  if(act==='del'){ if(!confirm('Delete key?')) return; await jsend(`/admin/api/keys/${btn.dataset.id}`,'DELETE',{},btn); toast('Deleted'); loadKeys(); }
});

let EDIT_ID = null;
function setExpiry(ms){
  const d = new Date(Date.now()+ms), p = n => String(n).padStart(2,'0');
  $('#kExpiry').value = `${d.getFullYear()}-${p(d.getMonth()+1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`;
}
function localDateTimeToMs(s){ if(!s) return NaN; const [dp,tp]=s.split('T'); const [y,m,d]=dp.split('-').map(Number); const [h,mi]=tp.split(':').map(Number); return new Date(y,m-1,d,h,mi).getTime(); }
function randomKey(){ const c='ABCDEFGHJKLMNPQRSTUVWXYZ23456789'; let o='FT-'; for(let i=0;i<16;i++) o+=c[Math.floor(Math.random()*c.length)]; $('#kKey').value=o; }
function toggleAllTools(){ const b=$$('.toolChk'), all=b.every(x=>x.checked); b.forEach(x=>x.checked=!all); updateSelAllBtn(); }
function updateSelAllBtn(){ const b=$$('.toolChk'), n=b.filter(x=>x.checked).length; $('#selAllBtn').textContent=n===b.length?'UNSELECT ALL':'SELECT ALL'; $('#toolsCountLabel').textContent=`Allowed Tools (${n}/${b.length})`; }
async function openKeyModal(k){
  EDIT_ID = k?k.id:null; $('#modalTitle').textContent = k?'EDIT KEY':'GENERATE KEY';
  $('#kKey').value=k?k.key:''; $('#kKey').disabled=!!k;
  $('#kName').value=k?(k.name||''):''; $('#kByName').value=k?(k.by_name||''):'';
  $('#kLimit').value=k?(k.req_limit||0):5000; $('#kPrice').value=k?(k.price||0):0; $('#kNote').value=k?(k.note||''):'';
  if(k&&k.expires_ms){ const d=new Date(k.expires_ms),p=n=>String(n).padStart(2,'0'); $('#kExpiry').value=`${d.getFullYear()}-${p(d.getMonth()+1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`; } else setExpiry(86400000);
  const td=await jget('/admin/api/tools'); const sel=k?(k.tools||'all').split(','):['all']; const all=sel.includes('all')||sel.length>=td.tools.length;
  $('#toolGrid').innerHTML=td.tools.map(t=>`<label class="tool-item"><input type="checkbox" class="toolChk" value="${esc(t.id)}" ${(all||sel.includes(t.id))?'checked':''}><span>${esc(t.emoji+' '+t.label)}</span></label>`).join('');
  updateSelAllBtn(); $('#keyModal').classList.add('show');
}
async function saveKey(){
  const tools=$$('.toolChk').filter(b=>b.checked).map(b=>b.value); if(!tools.length) return toast('Select a tool','err');
  const expires_ms=localDateTimeToMs($('#kExpiry').value);
  const payload={name:$('#kName').value.trim(),by_name:$('#kByName').value.trim(),tools:tools.length>=TOTAL_TOOLS?['all']:tools,
    expires_ms,req_limit:parseInt($('#kLimit').value||'0')||0,price:parseFloat($('#kPrice').value||'0')||0,note:$('#kNote').value.trim()};
  let r; if(EDIT_ID) r=await jsend('/admin/api/keys/'+EDIT_ID,'PATCH',payload,$('#saveKeyBtn'));
  else{ payload.key=$('#kKey').value.trim(); r=await jsend('/admin/api/keys','POST',payload,$('#saveKeyBtn')); }
  if(r&&r.ok){ toast('Saved'); closeModal('keyModal'); loadKeys(); } else toast(r&&r.error||'Failed','err');
}

let PEDIT_ID = null;
async function loadProducts(){
  const d = await jget('/admin/api/products');
  if(!d || !d.ok) return;
  $('#productsBody').innerHTML = d.products.map(p => `<tr>
    <td>${p.id}</td><td><b>${esc((p.emoji||'📦')+' '+p.name)}</b></td>
    <td class="mono">${esc(p.endpoints)}</td>
    <td>₹${p.price_1d||0}</td><td>₹${p.price_1w||0}</td><td>₹${p.price_1m||0}</td><td>₹${p.price_3m||0}</td><td>₹${p.price_lt||0}</td>
    <td>${p.status==='active'?'<span class="badge b-active">ACTIVE</span>':'<span class="badge b-susp">OFF</span>'}</td>
    <td>${p.maintenance?'<span class="badge b-maint">MAINT</span>':'<span style="color:var(--mut)">OK</span>'}</td>
    <td><div class="acts">
      <button class="btn ghost sm" data-act="edit" data-id="${p.id}">EDIT</button>
      <button class="btn amber sm" data-act="maint" data-id="${p.id}" data-m="${p.maintenance?1:0}">${p.maintenance?'UNMAINT':'MAINT'}</button>
      <button class="btn green sm" data-act="toggle" data-id="${p.id}" data-s="${p.status}">TOGGLE</button>
      <button class="btn red sm" data-act="del" data-id="${p.id}">DEL</button>
    </div></td></tr>`).join('');
}
async function applyDefaultPrices(btn){
  if(!confirm('Apply default prices to all APIs?')) return;
  const r = await jsend('/admin/api/products/apply-default-prices','POST',{},btn);
  toast(r&&r.ok?`Updated ${r.updated} APIs`:'Failed', r&&r.ok?'ok':'err'); loadProducts();
}
$('#productsBody').addEventListener('click', async e => {
  const btn = e.target.closest('button[data-act]'); if(!btn) return;
  const id = btn.dataset.id, act = btn.dataset.act;
  if(act==='edit'){ const d=await jget('/admin/api/products'); const p=d.products.find(x=>String(x.id)===id); if(p) openProductModal(p); return; }
  if(act==='maint'){ await jsend('/admin/api/products/'+id,'PATCH',{maintenance:btn.dataset.m==='1'?0:1},btn); toast('Maintenance updated — synced to / and /api'); loadProducts(); return; }
  if(act==='toggle'){ await jsend('/admin/api/products/'+id,'PATCH',{status:btn.dataset.s==='active'?'inactive':'active'},btn); toast('Status updated'); loadProducts(); return; }
  if(act==='del'){ if(!confirm('Delete product?')) return; await jsend('/admin/api/products/'+id,'DELETE',{},btn); toast('Deleted'); loadProducts(); }
});
function openProductModal(p){
  PEDIT_ID=p?p.id:null; $('#pModalTitle').textContent=p?'EDIT PRODUCT':'ADD PRODUCT';
  $('#pName').value=p?p.name:''; $('#pDesc').value=p?(p.description||''):''; $('#pEndpoints').value=p?(p.endpoints||''):'';
  $('#p1d').value=p?p.price_1d:0; $('#p1w').value=p?p.price_1w:0; $('#p1m').value=p?p.price_1m:0; $('#p3m').value=p?p.price_3m:0; $('#pLt').value=p?p.price_lt:0;
  $('#pStatus').value=p?p.status:'active'; $('#productModal').classList.add('show');
}
async function saveProduct(){
  const payload={name:$('#pName').value.trim(),description:$('#pDesc').value.trim(),endpoints:$('#pEndpoints').value.trim()||'all',
    price_1d:parseFloat($('#p1d').value)||0,price_1w:parseFloat($('#p1w').value)||0,price_1m:parseFloat($('#p1m').value)||0,
    price_3m:parseFloat($('#p3m').value)||0,price_lt:parseFloat($('#pLt').value)||0,status:$('#pStatus').value};
  const r = PEDIT_ID ? await jsend('/admin/api/products/'+PEDIT_ID,'PATCH',payload,$('#saveProductBtn')) : await jsend('/admin/api/products','POST',payload,$('#saveProductBtn'));
  if(r&&r.ok){ toast('Saved'); closeModal('productModal'); loadProducts(); } else toast(r&&r.error||'Failed','err');
}

async function loadUsers(){
  const d = await jget('/admin/api/users?q='+encodeURIComponent($('#userSearch').value.trim()));
  if(!d||!d.ok) return;
  $('#usersBody').innerHTML = d.users.length ? d.users.map(u => `<tr>
    <td><span class="badge ${u.source==='web'?'b-web':'b-tg'}">${esc(u.source)}</span></td>
    <td class="mono">${u.account_id}</td>
    <td>${esc(u.source==='web'?u.username:('@'+(u.username||'N/A')))}</td>
    <td>${esc(u.first_name||'')}</td>
    <td style="color:#34d399;font-weight:700">₹${Number(u.wallet||0).toFixed(2)}</td>
    <td>${u.reseller_active?'<span class="badge b-active">50% OFF</span>':'—'}</td>
    <td style="font-size:11px">${esc((u.created_at||'').slice(0,10))}</td>
    <td><div class="acts">
      <button class="btn green sm" data-act="add" data-src="${esc(u.source)}" data-id="${u.account_id}">+₹</button>
      <button class="btn amber sm" data-act="deduct" data-src="${esc(u.source)}" data-id="${u.account_id}">-₹</button>
    </div></td></tr>`).join('') : '<tr><td colspan="8" class="empty">No users yet</td></tr>';
}
$('#usersBody').addEventListener('click', e => {
  const b = e.target.closest('button[data-act]'); if(!b) return;
  $('#fSource').value = b.dataset.src; $('#fTgId').value = b.dataset.id; $('#fAction').value = b.dataset.act; $('#fAmount').value = '';
  $('#fundModal').classList.add('show');
});
async function submitFund(btn){
  const r = await jsend('/admin/api/users/fund','POST',{source:$('#fSource').value,tg_id:parseInt($('#fTgId').value),amount:parseFloat($('#fAmount').value),action:$('#fAction').value},btn);
  if(r&&r.ok){ toast('Updated · ₹'+r.wallet); closeModal('fundModal'); loadUsers(); } else toast(r&&r.error||'Failed','err');
}

async function loadOrders(){
  const d = await jget('/admin/api/orders?q='+encodeURIComponent($('#orderSearch').value.trim()));
  if(!d||!d.ok) return;
  $('#ordersBody').innerHTML = d.orders.length ? d.orders.map(o => `<tr>
    <td>#${o.id}</td><td><span class="badge ${o.source==='web'?'b-web':'b-tg'}">${esc(o.source||'tg')}</span></td>
    <td>${esc(o.username||o.tg_id)}</td><td><b>${esc(o.product_name)}</b></td><td>${esc(o.plan)}</td>
    <td>₹${Number(o.amount||0).toFixed(2)}</td><td class="mono">${esc(o.api_key)}</td>
    <td style="font-size:11px">${esc((o.created_at||'').slice(0,16).replace('T',' '))}</td></tr>`).join('') : '<tr><td colspan="8" class="empty">No orders yet</td></tr>';
}

async function loadResellers(){
  const d = await jget('/admin/api/resellers');
  if(!d||!d.ok) return;
  $('#resellersBody').innerHTML = d.resellers.length ? d.resellers.map(u => `<tr>
    <td><span class="badge ${u.source==='web'?'b-web':'b-tg'}">${esc(u.source)}</span></td>
    <td class="mono">${u.account_id}</td><td>${esc(u.username||'N/A')}</td><td>₹${Number(u.wallet||0).toFixed(2)}</td>
    <td>${u.reseller_active?'<span class="badge b-active">ACTIVE</span>':'<span class="badge b-exp">EXPIRED</span>'}</td>
    <td style="font-size:11px">${u.reseller_expires_at?new Date(u.reseller_expires_at).toLocaleDateString():'—'}</td>
    <td><button class="btn red sm" onclick="removeRes('${esc(u.source)}',${u.account_id})">REMOVE</button></td></tr>`).join('') : '<tr><td colspan="7" class="empty">No resellers</td></tr>';
}
async function removeRes(src, id){ if(!confirm('Remove reseller?')) return; await jsend(`/admin/api/resellers/${id}/remove`,'POST',{source:src}); toast('Removed'); loadResellers(); }

async function loadTutorials(){
  const d = await jget('/admin/api/tutorials');
  $('#tutorialsBody').innerHTML = d.tutorials.length ? d.tutorials.map(t => `<div class="card" style="margin-bottom:8px;display:flex;justify-content:space-between;align-items:center"><b>${esc(t.title)}</b><button class="btn red sm" onclick="delTut(${t.id})">DELETE</button></div>`).join('') : '<div class="empty">No tutorials yet.</div>';
}
async function delTut(id){ await jsend('/admin/api/tutorials/'+id,'DELETE'); loadTutorials(); }

async function loadLogs(){
  const d = await jget('/admin/api/logs?q='+encodeURIComponent($('#logSearch').value.trim()));
  $('#logsBody').innerHTML = d.logs.length ? d.logs.map(l => `<tr>
    <td style="font-size:10.5px">${esc((l.ts||'').slice(0,16).replace('T',' '))}</td>
    <td class="mono">${esc((l.key||'').slice(0,18))}</td><td>${esc(l.tool)}</td>
    <td style="font-size:10.5px">${esc(l.query)}</td><td style="font-size:10.5px">${esc((l.ip||'').slice(0,18))}</td>
    <td>${l.status==='OK'?'<span class="badge b-active">OK</span>':'<span class="badge b-exp">'+esc(l.status)+'</span>'}</td></tr>`).join('') : '<tr><td colspan="6" class="empty">No logs</td></tr>';
}

async function renderDocs(){
  $('#baseUrl').textContent = location.origin + '/api';
  const d = await jget('/admin/api/tools');
  $('#docsList').innerHTML = d.tools.map(t => {
    const u = `${location.origin}/api/${t.id}?key=YOUR_API_KEY&` + t.params.map(p=>`${p}=YOUR_${p.toUpperCase()}`).join('&');
    return `<div class="card" style="margin-bottom:8px"><div style="display:flex;justify-content:space-between;gap:8px;align-items:center"><b>${esc(t.emoji+' '+t.label)}</b><button class="btn ghost sm" onclick="copyText('${esc(u)}')">COPY</button></div><div class="mono" style="margin-top:6px">${esc(u)}</div></div>`;
  }).join('');
}

async function loadSettings(){
  const d = await jget('/admin/api/telegram/config');
  if(!d||!d.ok) return;
  $('#tgToken').value = d.token || ''; $('#tgChat').value = d.chat_id || '';
  $('#tgChannel').value = d.channel_id || ''; $('#supportUser').value = d.support_username || '';
  $('#resellerPrice').value = d.reseller_price || 149; $('#publicUrl').value = d.public_url || location.origin;
  $('#fpApiKey').placeholder = d.fampay_key_set ? '●●●●● (saved)' : 'fam_...';
  $('#maintToggle').checked = !!d.maintenance;
  $('#tgTokenStatus').textContent = d.token ? 'Token saved (...' + d.token.slice(-8) + ')' : 'Not set — bot cannot start without a token';
  renderDiag(d.bot_running, d.bot_info);
}
function renderDiag(running, info){
  info = info || {};
  $('#botDiag').innerHTML =
    `Polling running : ${running ? 'YES' : 'NO'}\n` +
    `Mode            : ${esc(info.mode || 'stopped')}\n` +
    `Bot username    : ${info.username ? '@' + esc(info.username) : '(not verified yet)'}\n` +
    `Poll cycles     : ${info.poll_cycles || 0}\n` +
    `Started at      : ${esc(info.started_at || '—')}\n` +
    `Last update     : ${esc(info.last_update_at || '—')}\n` +
    `Last error      : ${esc(info.last_error || 'none')}`;
}
async function saveTgToken(btn){ const r=await jsend('/admin/api/telegram/save-token','POST',{token:$('#tgToken').value.trim()},btn); toast(r&&r.ok?'Connected @'+r.bot_username:(r&&r.error||'Failed'), r&&r.ok?'ok':'err'); loadSettings(); }
async function saveTgChat(btn){ await jsend('/admin/api/telegram/save-chat','POST',{chat_id:$('#tgChat').value.trim()},btn); toast('Saved'); }
async function saveTgChannel(btn){ await jsend('/admin/api/telegram/save-channel','POST',{channel_id:$('#tgChannel').value.trim()},btn); toast('Saved'); }
async function saveSupport(btn){ await jsend('/admin/api/telegram/save-support','POST',{support_username:$('#supportUser').value.trim()},btn); toast('Saved'); }
async function saveResellerPrice(btn){ await jsend('/admin/api/telegram/save-reseller-price','POST',{price:parseFloat($('#resellerPrice').value)||149},btn); toast('Saved'); }
async function savePublicUrl(btn){ await jsend('/admin/api/settings/public-url','POST',{url:$('#publicUrl').value.trim()},btn); toast('Saved'); }
async function saveFamPay(btn){ const r=await jsend('/admin/api/telegram/save-fampay','POST',{api_key:$('#fpApiKey').value.trim()},btn); if(r&&r.ok){ toast('FamPay key saved'); $('#fpApiKey').value=''; loadSettings(); } }
async function toggleMaintenance(){ const en=$('#maintToggle').checked; await jsend('/admin/api/telegram/maintenance','POST',{enabled:en}); toast(en?'Global Maintenance ON':'Global Maintenance OFF'); }
async function installBot(btn){ const r=await jsend('/admin/api/telegram/install','POST',{},btn); toast(r&&r.ok?'Bot poller started':'Failed: '+(r&&r.error), r&&r.ok?'ok':'err'); loadSettings(); }
async function testBot(btn){ const r=await jsend('/admin/api/telegram/test','POST',{},btn); toast(r&&r.ok?'Test message sent':'Failed: '+(r&&r.error), r&&r.ok?'ok':'err'); }
async function showTgStatus(){ const d=await jget('/admin/api/telegram/status'); if(d&&d.ok){ renderDiag(d.running, d.bot_info); toast('Diagnostics refreshed'); } }

loadOverview();
</script>
</body></html>"""


# ============================================================
#              STARTUP (works under BOTH python & gunicorn)
# ============================================================
_init_runtime()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
