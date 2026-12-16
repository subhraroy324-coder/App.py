# ============================================================
#  SHAYAN_EXPLORER · OSINT API MARKETPLACE BOT (v14)
#  FamPay Gateway + QR Center Logo Upload/Remove
# ============================================================

import os, sqlite3, secrets, requests, threading, time, re, base64, json, io, struct, zlib
from datetime import datetime, timezone, timedelta
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash
from flask import Flask, request, jsonify, session, redirect, Response, has_request_context

try:
    from PIL import Image, ImageDraw
    HAS_PIL = True
except Exception:
    HAS_PIL = False

# ----------------------------- CONFIG -----------------------------
APP_DIR = os.path.dirname(os.path.abspath(__file__))

def _resolve_db_path():
    env_path = os.environ.get("DB_PATH")
    if env_path: return env_path
    if os.path.isdir("/data"): return "/data/osint.db"
    if os.environ.get("VERCEL"): return "/tmp/osint.db"
    return os.path.join(APP_DIR, "osint.db")

DB_PATH = _resolve_db_path()
try:
    d = os.path.dirname(DB_PATH)
    if d: os.makedirs(d, exist_ok=True)
except Exception: pass

ADMIN_USER = os.environ.get("ADMIN_USER", "vernex")
ADMIN_PASS = os.environ.get("ADMIN_PASS", "vernex@16vx")
SECRET_KEY = os.environ.get("SECRET_KEY", "shayan-explorer-super-secret-key")

UPSTREAM_BASE = os.environ.get("UPSTREAM_BASE", "https://ft-osint-api.duckdns.org/api").rstrip("/")
UPSTREAM_KEY  = os.environ.get("UPSTREAM_KEY", "explorer16")
MUSIC_API_BASE = os.environ.get("MUSIC_API_BASE", "https://music-downoader-api.froxtdevil.workers.dev").rstrip("/")

BRAND = os.environ.get("BRAND", "SHAYAN_EXPLORER")
TELEGRAM_CONTACT = os.environ.get("TELEGRAM_CONTACT", "asgardx5").strip().lstrip("@")
TELEGRAM_URL = f"https://t.me/{TELEGRAM_CONTACT}"

DEFAULT_FAMPAY_API_KEY = "fam_4931e418dd77ad299762d65f7f6c9a5e525db6d7"

app = Flask(__name__)
app.secret_key = SECRET_KEY
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax", JSON_SORT_KEYS=False)

# ----------------------------- PRICE TIERS ------------------------
DEFAULT_PLAN_PRICES = {
    "basic":   (10, 35,  90, 220,  650),
    "phone":   (15, 50, 120, 300,  900),
    "kyc":     (25, 80, 200, 500, 1500),
    "vehicle": (20, 60, 150, 380, 1200),
    "upi":     (18, 55, 135, 340, 1000),
    "social":  (12, 40, 100, 250,  750),
    "utility": ( 8, 25,  60, 150,  450),
    "special": (10, 30,  80, 200,  600),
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
    {"id": "pk",          "label": "Phone Lookup (PK)",   "params": ["num"],             "path": "pk"},
    {"id": "number",      "label": "Number Lookup",       "params": ["num"],             "path": "number"},
    {"id": "name",        "label": "Name Lookup",         "params": ["name"],            "path": "name"},
    {"id": "aadhar",      "label": "Aadhaar Info",        "params": ["num"],             "path": "aadhar"},
    {"id": "adharfamily", "label": "Aadhaar Family",      "params": ["num"],             "path": "adharfamily"},
    {"id": "upi",         "label": "UPI Info",            "params": ["upi"],             "path": "upi"},
    {"id": "numtoupi",    "label": "Number → UPI",        "params": ["num"],             "path": "numtoupi"},
    {"id": "pan",         "label": "PAN Info",            "params": ["pan"],             "path": "pan"},
    {"id": "vehicle",     "label": "Vehicle Info",        "params": ["vehicle"],         "path": "vehicle"},
    {"id": "veh2num",     "label": "Vehicle → Number",    "params": ["vehicle"],         "path": "veh2num"},
    {"id": "challan",     "label": "Vehicle Challan",     "params": ["vehicle"],         "path": "challan"},
    {"id": "bomber",      "label": "SMS Bomber",          "params": ["number", "counter"], "path": "bomber"},
    {"id": "adv",         "label": "Advanced Lookup",     "params": ["num"],             "path": "adv"},
    {"id": "paytm",       "label": "Paytm Info",          "params": ["num"],             "path": "paytm"},
    {"id": "imei",        "label": "IMEI Info",           "params": ["imei"],            "path": "imei"},
    {"id": "calltracer",  "label": "Call Tracer",         "params": ["num"],             "path": "calltracer"},
    {"id": "ifsc",        "label": "IFSC Info",           "params": ["ifsc"],            "path": "ifsc"},
    {"id": "pincode",     "label": "Pincode Info",        "params": ["pin"],             "path": "pincode"},
    {"id": "ip",          "label": "IP Info",             "params": ["ip"],              "path": "ip"},
    {"id": "ff",          "label": "Free Fire Info",      "params": ["uid"],             "path": "ff"},
    {"id": "bgmi",        "label": "BGMI Info",           "params": ["uid"],             "path": "bgmi"},
    {"id": "snap",        "label": "Snapchat Info",       "params": ["username"],        "path": "snap"},
    {"id": "email",       "label": "Email → Info",        "params": ["email"],           "path": "email"},
    {"id": "git",         "label": "GitHub Lookup",       "params": ["username"],        "path": "git"},
    {"id": "insta",       "label": "Instagram Info",      "params": ["username"],        "path": "insta"},
    {"id": "tg",          "label": "Telegram Username",   "params": ["info"],            "path": "tg"},
    {"id": "tgidinfo",    "label": "Telegram ID → Num",   "params": ["id"],              "path": "tgidinfo"},
    {"id": "numleak",     "label": "Number Leak Check",   "params": ["num"],             "path": "numleak"},
    {"id": "voter",       "label": "Voter ID Lookup",     "params": ["id"],              "path": "voter"},
    {"id": "num2pic",     "label": "Number → Picture",    "params": ["number"],          "path": "num2pic"},
    {"id": "name2gstin",  "label": "Name → GSTIN",        "params": ["name"],            "path": "name2gstin"},
    {"id": "panadv",      "label": "PAN Advanced",        "params": ["pan"],             "path": "panadv"},
    {"id": "gstreturns",  "label": "GST Returns",         "params": ["gstin", "financial_year"], "path": "gstreturns"},
    {"id": "gstin2pan",   "label": "GSTIN → PAN",         "params": ["gstin"],           "path": "gstin2pan"},
    {"id": "fastag",      "label": "FASTag Info",         "params": ["vehicle"],         "path": "fastag"},
    {"id": "rcpdf",       "label": "RC PDF",              "params": ["vehicle"],         "path": "rcpdf"},
    {"id": "num2veh",     "label": "Number → Vehicle",    "params": ["num"],             "path": "num2veh"},
    {"id": "rcchip",      "label": "RC Chip Info",        "params": ["vehicle"],         "path": "rcchip"},
    {"id": "veh2",        "label": "Vehicle Info v2",     "params": ["vehicle"],         "path": "veh2"},
    {"id": "pantogstin",  "label": "PAN → GSTIN",         "params": ["pan"],             "path": "pantogstin"},
    {"id": "music",       "label": "Music Downloader",    "params": ["song"],            "path": "__MUSIC__"},
]
for _t in TOOLS:
    _t["emoji"] = TOOL_EMOJI.get(_t["id"], "📦")

TOOL_MAP = {t["id"]: t for t in TOOLS}
TOTAL_TOOLS = len(TOOLS)

# ----------------------------- DB HELPERS ------------------------
def _conn():
    c = sqlite3.connect(DB_PATH, timeout=30)
    c.row_factory = sqlite3.Row
    return c

def db_fetch(sql, args=()):
    c = _conn()
    try: return [dict(r) for r in c.execute(sql, args).fetchall()]
    finally: c.close()

def db_one(sql, args=()):
    rows = db_fetch(sql, args)
    return rows[0] if rows else None

def db_write(sql, args=()):
    c = _conn()
    try:
        cur = c.execute(sql, args); c.commit()
        return cur.lastrowid
    finally: c.close()

def now_utc(): return datetime.now(timezone.utc)

def iso(dt):
    if dt is None: return None
    if dt.tzinfo is None: dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")

def parse_iso(s):
    if not s: return None
    try:
        s = str(s).replace("Z", "+00:00").strip()
        d = datetime.fromisoformat(s)
        if d.tzinfo is None: d = d.replace(tzinfo=timezone.utc)
        return d.astimezone(timezone.utc)
    except Exception:
        try:
            ms = float(s)
            return datetime.fromtimestamp(ms / 1000.0, tz=timezone.utc)
        except Exception: return None

def ms_to_iso(ms):
    try: return iso(datetime.fromtimestamp(float(ms) / 1000.0, tz=timezone.utc))
    except Exception: return None

def humanize_expiry(exp):
    if not exp: return "never"
    delta = (exp - now_utc()).total_seconds()
    if delta <= 0:
        secs = int(-delta)
        if secs < 60: return f"expired {secs}s ago"
        if secs < 3600: return f"expired {secs//60}m ago"
        if secs < 86400: return f"expired {secs//3600}h ago"
        return f"expired {secs//86400}d ago"
    secs = int(delta)
    if secs < 60: return f"in {secs}s"
    if secs < 3600: return f"in {secs//60}m"
    if secs < 86400: return f"in {secs//3600}h"
    return f"in {secs//86400}d"

def parse_duration(s):
    if not s: return None
    s = str(s).strip().lower()
    m = re.fullmatch(r"(\d+)\s*([smhdwy])", s)
    if not m: return None
    n = int(m.group(1)); unit = m.group(2)
    if unit == 's': return timedelta(seconds=n)
    if unit == 'm': return timedelta(minutes=n)
    if unit == 'h': return timedelta(hours=n)
    if unit == 'd': return timedelta(days=n)
    if unit == 'w': return timedelta(weeks=n)
    if unit == 'y': return timedelta(days=365 * n)
    return None

# ----------------------------- SETTINGS --------------------------
def get_setting(key, default=''):
    row = db_one("SELECT value FROM settings WHERE key = ?", (key,))
    return row["value"] if row else default

def set_setting(key, value):
    db_write("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
             (key, value if value is not None else ''))

def get_bot_token(): return get_setting("tg_bot_token") or os.environ.get("TELEGRAM_BOT_TOKEN", "")
def get_bot_chat(): return get_setting("tg_chat_id") or os.environ.get("TELEGRAM_ADMIN_CHAT_ID", "")
def get_bot_secret(): return get_setting("tg_webhook_secret") or os.environ.get("TELEGRAM_WEBHOOK_SECRET", "")
def get_public_url(): return get_setting("public_base_url") or os.environ.get("PUBLIC_BASE_URL", "")
def get_channel_id(): return get_setting("tg_channel_id", "")
def get_support_username(): return get_setting("support_username", TELEGRAM_CONTACT).lstrip("@")
def get_fampay_key(): return get_setting("fampay_api_key", DEFAULT_FAMPAY_API_KEY)
def get_qr_logo_b64(): return get_setting("qr_logo_b64", "")
def is_maintenance(): return get_setting("maintenance_mode", "0") == "1"
def is_admin_user(tg_id):
    a = get_bot_chat().strip()
    return bool(a) and str(tg_id) == a

def _public_base():
    saved = get_public_url().strip().rstrip("/")
    if saved: return saved
    if has_request_context():
        try: return request.host_url.rstrip("/")
        except Exception: pass
    env_url = (os.environ.get("PUBLIC_BASE_URL")
               or os.environ.get("RAILWAY_PUBLIC_DOMAIN")
               or os.environ.get("RENDER_EXTERNAL_URL")
               or "").strip().rstrip("/")
    if env_url:
        if not env_url.startswith("http"): env_url = "https://" + env_url
        return env_url
    return "https://asgard-x5.up.railway.app"

def _tool_emoji_from_endpoint(endpoints_str):
    ends = (endpoints_str or "").strip().split(",")
    first = ends[0].strip() if ends else ""
    return TOOL_EMOJI.get(first, "📦")

def is_active_reseller(user):
    if not user: return False
    if user.get("reseller_status") != "approved": return False
    exp = parse_iso(user.get("reseller_expires_at"))
    if not exp: return False
    return now_utc() < exp

def refresh_user_reseller_status(user):
    if not user: return user
    if user.get("reseller_status") == "approved":
        exp = parse_iso(user.get("reseller_expires_at"))
        if exp and now_utc() >= exp:
            db_write("UPDATE users SET reseller_status='none', reseller_expires_at=NULL WHERE tg_id=?",
                     (user["tg_id"],))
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
        if not tier: continue
        if not force and any(float(p.get(k) or 0) > 0 for k in ("price_1d","price_1w","price_1m","price_3m","price_lt")):
            continue
        p1d, p1w, p1m, p3m, plt = DEFAULT_PLAN_PRICES[tier]
        db_write("UPDATE api_products SET price_1d=?, price_1w=?, price_1m=?, price_3m=?, price_lt=? WHERE id=?",
                 (p1d, p1w, p1m, p3m, plt, p["id"]))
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
                "INSERT INTO api_products(name,description,endpoints,price_1d,price_1w,price_1m,price_3m,price_lt,status,maintenance,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (f"{t['label']}", f"{emo} 🔗 Params: {params_txt}", t["id"],
                 p1d, p1w, p1m, p3m, plt, "active", 0, iso(now_utc()))
            )
    apply_default_prices(force=False)

def init_db():
    c = _conn()
    try:
        c.execute("PRAGMA journal_mode=WAL")
        c.executescript("""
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
        CREATE TABLE IF NOT EXISTS wallet_txns(
            id INTEGER PRIMARY KEY AUTOINCREMENT, tg_id INTEGER NOT NULL,
            amount REAL NOT NULL, type TEXT NOT NULL, status TEXT DEFAULT 'pending',
            razorpay_qr_id TEXT DEFAULT '', razorpay_payment_id TEXT DEFAULT '',
            fampay_order_id TEXT DEFAULT '',
            description TEXT DEFAULT '', created_at TEXT NOT NULL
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
            expires_at TEXT, status TEXT DEFAULT 'active', created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS tutorials(
            id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,
            file_id TEXT NOT NULL, file_type TEXT DEFAULT 'video', created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_logs_key ON logs(key);
        CREATE INDEX IF NOT EXISTS idx_logs_ts  ON logs(ts);
        CREATE INDEX IF NOT EXISTS idx_users_tg ON users(tg_id);
        CREATE INDEX IF NOT EXISTS idx_orders_tg ON orders(tg_id);
        """)
        try: c.execute("ALTER TABLE api_products ADD COLUMN maintenance INTEGER DEFAULT 0")
        except sqlite3.OperationalError: pass
        try: c.execute("ALTER TABLE users ADD COLUMN reseller_expires_at TEXT")
        except sqlite3.OperationalError: pass
        try: c.execute("ALTER TABLE wallet_txns ADD COLUMN fampay_order_id TEXT DEFAULT ''")
        except sqlite3.OperationalError: pass
        c.commit()
    finally:
        c.close()
    try: seed_products()
    except Exception as e: print(f"[seed] {e}")

init_db()

# ============================================================
#       QR IMAGE COMPOSITOR (Pillow + Pure-Python PNG Fallback)
# ============================================================
def _paeth(a, b, c):
    p = a + b - c
    pa = abs(p - a); pb = abs(p - b); pc = abs(p - c)
    if pa <= pb and pa <= pc: return a
    if pb <= pc: return b
    return c

def _decode_png_rgb(data):
    """Decode non-interlaced 8-bit PNG (types 0,2,3,6) to (w,h,bytearray RGB)."""
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Not PNG")
    pos = 8
    width = height = bit_depth = color_type = interlace = 0
    idat = bytearray()
    palette = []
    while pos + 8 <= len(data):
        length = struct.unpack(">I", data[pos:pos+4])[0]
        ctype = data[pos+4:pos+8]
        chunk = data[pos+8:pos+8+length]
        pos += 12 + length
        if ctype == b"IHDR":
            width, height, bit_depth, color_type, _, _, interlace = struct.unpack(">IIBBBBB", chunk)
        elif ctype == b"PLTE":
            for i in range(0, len(chunk), 3):
                palette.append((chunk[i], chunk[i+1], chunk[i+2]))
        elif ctype == b"IDAT":
            idat.extend(chunk)
        elif ctype == b"IEND":
            break
    if bit_depth != 8 or interlace != 0:
        raise ValueError("Unsupported PNG format")
    bpp = {0: 1, 2: 3, 3: 1, 6: 4}.get(color_type)
    if not bpp:
        raise ValueError("Unsupported color type")
    raw = zlib.decompress(bytes(idat))
    stride = width * bpp
    out = bytearray(height * stride)
    prev = bytearray(stride)
    idx = 0
    for y in range(height):
        ftype = raw[idx]; idx += 1
        line = bytearray(raw[idx:idx+stride]); idx += stride
        if ftype == 1:  # Sub
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 0xFF
        elif ftype == 2:  # Up
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif ftype == 3:  # Average
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                b = prev[i]
                line[i] = (line[i] + ((a + b) >> 1)) & 0xFF
        elif ftype == 4:  # Paeth
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + _paeth(a, b, c)) & 0xFF
        out[y*stride:(y+1)*stride] = line
        prev = line

    rgb = bytearray(width * height * 3)
    if color_type == 2:
        rgb[:] = out
    elif color_type == 6:
        for i in range(width * height):
            r, g, b, a = out[i*4:i*4+4]
            rgb[i*3] = (r * a + 255 * (255 - a)) // 255
            rgb[i*3+1] = (g * a + 255 * (255 - a)) // 255
            rgb[i*3+2] = (b * a + 255 * (255 - a)) // 255
    elif color_type == 0:
        for i in range(width * height):
            g = out[i]
            rgb[i*3] = rgb[i*3+1] = rgb[i*3+2] = g
    elif color_type == 3:
        for i in range(width * height):
            pi = out[i]
            if pi < len(palette):
                r, g, b = palette[pi]
                rgb[i*3], rgb[i*3+1], rgb[i*3+2] = r, g, b
    return width, height, rgb

def _encode_rgb_png(width, height, rgb):
    def chunk(ctype, data):
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", zlib.crc32(ctype + data) & 0xFFFFFFFF)
    raw = bytearray()
    stride = width * 3
    for y in range(height):
        raw.append(0)
        raw.extend(rgb[y*stride:(y+1)*stride])
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" +
            chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 6)) +
            chunk(b"IEND", b""))

def _parse_data_uri(data_uri):
    if not data_uri: return None, None
    if "," in data_uri:
        hdr, b64 = data_uri.split(",", 1)
        mime = "image/png"
        if ":" in hdr: mime = hdr.split(":")[1].split(";")[0]
        return mime, base64.b64decode(b64)
    return "image/png", base64.b64decode(data_uri)

def compose_qr_with_logo(qr_png_bytes, logo_data_uri=None):
    """Overlay uploaded logo in center of QR PNG. Works with Pillow or pure-Python fallback."""
    if not logo_data_uri:
        return qr_png_bytes
    try:
        _, logo_bytes = _parse_data_uri(logo_data_uri)
        if not logo_bytes:
            return qr_png_bytes
    except Exception:
        return qr_png_bytes

    # 1) Try Pillow first
    if HAS_PIL:
        try:
            qr = Image.open(io.BytesIO(qr_png_bytes)).convert("RGB")
            logo = Image.open(io.BytesIO(logo_bytes)).convert("RGBA")
            qw, qh = qr.size
            max_logo = int(min(qw, qh) * 0.23)
            if max_logo < 32: max_logo = 32
            logo.thumbnail((max_logo, max_logo), Image.LANCZOS)
            lw, lh = logo.size
            pad = max(6, int(min(qw, qh) * 0.025))
            box_w, box_h = lw + pad * 2, lh + pad * 2
            bx = (qw - box_w) // 2
            by = (qh - box_h) // 2
            draw = ImageDraw.Draw(qr)
            draw.rounded_rectangle([bx, by, bx + box_w, by + box_h], radius=max(4, pad), fill=(255, 255, 255))
            qr.paste(logo, ((qw - lw) // 2, (qh - lh) // 2), logo)
            out = io.BytesIO()
            qr.save(out, format="PNG")
            return out.getvalue()
        except Exception as e:
            print(f"[qr-logo-PIL] {e}")

    # 2) Pure-Python PNG fallback
    try:
        qw, qh, qr_rgb = _decode_png_rgb(qr_png_bytes)
        try:
            lw, lh, l_rgb = _decode_png_rgb(logo_bytes)
        except Exception:
            return qr_png_bytes
        max_logo = max(32, int(min(qw, qh) * 0.23))
        scale = min(max_logo / lw, max_logo / lh)
        nw = max(1, int(lw * scale))
        nh = max(1, int(lh * scale))
        pad = max(6, int(min(qw, qh) * 0.025))
        bw, bh = nw + pad * 2, nh + pad * 2
        bx = (qw - bw) // 2
        by = (qh - bh) // 2
        # Fill white box
        for y in range(max(0, by), min(qh, by + bh)):
            row_off = y * qw * 3
            for x in range(max(0, bx), min(qw, bx + bw)):
                p = row_off + x * 3
                qr_rgb[p] = qr_rgb[p+1] = qr_rgb[p+2] = 255
        # Paste resized logo (nearest neighbor)
        ox = (qw - nw) // 2
        oy = (qh - nh) // 2
        for y in range(nh):
            sy = min(lh - 1, int(y * lh / nh))
            for x in range(nw):
                sx = min(lw - 1, int(x * lw / nw))
                sp = (sy * lw + sx) * 3
                dp = ((oy + y) * qw + (ox + x)) * 3
                qr_rgb[dp:dp+3] = l_rgb[sp:sp+3]
        return _encode_rgb_png(qw, qh, qr_rgb)
    except Exception as e:
        print(f"[qr-logo-pure] {e}")
        return qr_png_bytes

# ----------------------------- AUTH ------------------------------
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

# ----------------------------- KEY HELPERS -----------------------
def key_state(row):
    if not row: return row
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
    return jsonify(ok=False, error=kind, title=title, message=message, advice=advice,
                   contact=f"@{TELEGRAM_CONTACT}", contact_url=TELEGRAM_URL,
                   buy_url=TELEGRAM_URL, brand=BRAND), status_code

def check_key(key, tool_id):
    row = db_one("SELECT * FROM api_keys WHERE key = ?", (key,))
    if not row:
        return None, _err_response("invalid", "❌ Invalid API Key",
            "The API key you provided does not exist.", f"💎 Buy from @{TELEGRAM_CONTACT}", 401)
    if row["status"] != "active":
        return None, _err_response("suspended", "🚫 Key Suspended",
            "This key has been suspended.", f"📩 Contact @{TELEGRAM_CONTACT}", 403)
    exp = parse_iso(row["expires_at"])
    if exp and now_utc() >= exp:
        return None, _err_response("expired", "⛔ Key Expired",
            f"Expired on {exp.strftime('%d %b %Y %H:%M UTC')}.",
            f"💎 Buy a fresh key · @{TELEGRAM_CONTACT}", 403)
    allowed = (row["tools"] or "all").split(",")
    if "all" not in allowed and tool_id not in allowed:
        return None, _err_response("forbidden", "🔒 Tool Not Allowed",
            f"Your key is not authorised for '{tool_id}'.",
            f"💎 Upgrade · @{TELEGRAM_CONTACT}", 403)
    lim = int(row["req_limit"] or 0)
    if lim > 0 and int(row["req_count"] or 0) >= lim:
        return None, _err_response("limit", "📊 Request Limit Reached",
            f"Used {row['req_count']}/{lim} requests.",
            f"💎 Buy more · @{TELEGRAM_CONTACT}", 429)
    return row, None

def log_request(key, name, tool, query, status):
    db_write("INSERT INTO logs(key,name,tool,query,ip,status,ts) VALUES (?,?,?,?,?,?,?)",
             (key, name, tool, str(query)[:400],
              request.headers.get("X-Forwarded-For", request.remote_addr or ""),
              status, iso(now_utc())))

# ============================================================
#              FAMPAY GATEWAY · API helpers
# ============================================================
FAMPAY_BASE = "https://famgateway.in"

def fampay_create_order(amount_inr, tg_id, customer_name=""):
    api_key = get_fampay_key()
    if not api_key:
        return {"error": "FamPay API key not configured"}
    try:
        payload = {
            "api_key": api_key,
            "amount": float(round(amount_inr, 2)),
            "customer_name": customer_name or f"User {tg_id}",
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
            params={"api_key": api_key, "order_id": order_id}, timeout=15)
        return r.json()
    except Exception as e:
        return {"error": str(e)}

def build_qr_with_logo(order_data, amount):
    """Fetch FamPay QR or generate PNG QR, then embed uploaded logo in center if set."""
    qr_url = (order_data.get("qr_url") or "").strip()
    checkout_url = (order_data.get("checkout_url") or "").strip()
    qr_data = (order_data.get("qr_data") or order_data.get("upi_uri") or "").strip()
    logo_b64 = get_qr_logo_b64()

    qr_png_bytes = None

    # 1) Try fetching qr_url directly if it's an image URL
    if qr_url.startswith("http"):
        try:
            r = requests.get(qr_url, timeout=20)
            ctype = (r.headers.get("Content-Type") or "").lower()
            if r.status_code == 200 and ("image/png" in ctype or "image/jpeg" in ctype or "image/jpg" in ctype):
                if HAS_PIL:
                    qr_png_bytes = r.content
                else:
                    if "image/png" in ctype or r.content.startswith(b"\x89PNG"):
                        qr_png_bytes = r.content
                    else:
                        # JPEG without Pillow -> regenerate PNG via qrserver below
                        qr_png_bytes = None
        except Exception:
            qr_png_bytes = None

    # 2) Fallback / standard PNG QR generation via qrserver
    if qr_png_bytes is None:
        encode_val = qr_data or checkout_url or qr_url or f"FamPay Order ₹{amount}"
        qr_api = f"https://api.qrserver.com/v1/create-qr-code/?size=500x500&data={requests.utils.quote(encode_val, safe='')}&bgcolor=ffffff&color=000000&margin=10"
        try:
            r = requests.get(qr_api, timeout=20)
            if r.status_code == 200 and r.content.startswith(b"\x89PNG"):
                qr_png_bytes = r.content
        except Exception:
            qr_png_bytes = None

    if qr_png_bytes is None:
        return None

    # 3) Composite logo in center
    if logo_b64:
        qr_png_bytes = compose_qr_with_logo(qr_png_bytes, logo_b64)
    return qr_png_bytes

# ============================================================
#              TELEGRAM BOT CORE
# ============================================================
TG_STATE = {}
TG_OFFSET = 0
TG_POLL_RUNNING = False

def _tg_api(method, **params):
    token = get_bot_token()
    if not token: return None
    try:
        r = requests.post(f"https://api.telegram.org/bot{token}/{method}", json=params, timeout=25)
        return r.json()
    except Exception:
        return None

def _tg_send(chat_id, text, reply_markup=None, parse_mode="HTML"):
    params = {"chat_id": chat_id, "text": text, "parse_mode": parse_mode, "disable_web_page_preview": True}
    if reply_markup: params["reply_markup"] = reply_markup
    return _tg_api("sendMessage", **params)

def _tg_photo(chat_id, photo, caption=None, reply_markup=None):
    params = {"chat_id": chat_id, "photo": photo}
    if caption: params["caption"] = caption[:1020]; params["parse_mode"] = "HTML"
    if reply_markup: params["reply_markup"] = reply_markup
    return _tg_api("sendPhoto", **params)

def _tg_send_photo_bytes(chat_id, image_bytes, filename="qr.png", caption=None, reply_markup=None):
    token = get_bot_token()
    if not token: return None
    url = f"https://api.telegram.org/bot{token}/sendPhoto"
    data = {"chat_id": str(chat_id)}
    if caption:
        data["caption"] = caption[:1020]
        data["parse_mode"] = "HTML"
    if reply_markup:
        data["reply_markup"] = json.dumps(reply_markup)
    try:
        files = {"photo": (filename, image_bytes, "image/png")}
        r = requests.post(url, data=data, files=files, timeout=30)
        return r.json()
    except Exception:
        return None

def _tg_edit(chat_id, message_id, text, reply_markup=None):
    params = {"chat_id": chat_id, "message_id": message_id, "text": text, "parse_mode": "HTML", "disable_web_page_preview": True}
    if reply_markup: params["reply_markup"] = reply_markup
    return _tg_api("editMessageText", **params)

def _tg_delete(chat_id, message_id):
    return _tg_api("deleteMessage", chat_id=chat_id, message_id=message_id)

def _tg_answer_cb(cb_id, text="", show_alert=False):
    return _tg_api("answerCallbackQuery", callback_query_id=cb_id, text=text, show_alert=show_alert)

def _tg_video(chat_id, file_id, caption=None):
    params = {"chat_id": chat_id, "video": file_id}
    if caption: params["caption"] = caption[:1020]; params["parse_mode"] = "HTML"
    return _tg_api("sendVideo", **params)

def _gen_password(n=12):
    alphabet = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKMNPQRSTUVWXYZ23456789"
    return ''.join(secrets.choice(alphabet) for _ in range(n))

def _fmt_duration(td):
    if not td: return "never"
    total = int(td.total_seconds())
    days = total // 86400; hours = (total % 86400) // 3600; mins = (total % 3600) // 60
    parts = []
    if days: parts.append(f"{days}d")
    if hours: parts.append(f"{hours}h")
    if mins and not days: parts.append(f"{mins}m")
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
    if not password: password = _gen_password(12)
    db_write("INSERT INTO members(username,password_hash,name,created_at,status,created_by,expires_at) VALUES(?,?,?,?,?,?,?)",
             (username, generate_password_hash(password), username, iso(now_utc()),
              "active", "telegram", expires_at))
    base = _public_base()
    text = (
        "✅ <b>Member Created!</b>\n\n"
        f"👤 <b>Username:</b>\n<code>{username}</code>\n\n"
        f"🔑 <b>Password:</b>\n<code>{password}</code>\n\n"
        f"⏱ <b>Duration:</b> {_fmt_duration(td)}\n"
        f"📅 <b>Expires:</b> {parse_iso(expires_at).strftime('%d %b %Y · %H:%M UTC')}\n\n"
        f"🌐 <b>Login URL:</b>\n<code>{base}/admin/login</code>"
    )
    return True, text

# ---------------------- User management --------------------------
def ensure_user(tg_id, username="", first_name=""):
    row = db_one("SELECT * FROM users WHERE tg_id = ?", (tg_id,))
    if not row:
        db_write("INSERT INTO users(tg_id,username,first_name,wallet,reseller_status,created_at) VALUES (?,?,?,0,'none',?)",
                 (tg_id, username or "", first_name or "", iso(now_utc())))
        row = db_one("SELECT * FROM users WHERE tg_id = ?", (tg_id,))
    else:
        db_write("UPDATE users SET username=?, first_name=?, last_active=? WHERE tg_id=?",
                 (username or row["username"], first_name or row["first_name"], iso(now_utc()), tg_id))
        row = refresh_user_reseller_status(row)
    return row

def notify_channel(tg_id, username, product_name, amount, wallet_balance, api_key):
    ch = get_channel_id().strip()
    if not ch: return
    text = (
        f"🛒 <b>NEW API PURCHASE</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"👤 <b>User:</b> @{username or 'N/A'}\n"
        f"🆔 <b>TG ID:</b> <code>{tg_id}</code>\n"
        f"📦 <b>API:</b> {product_name}\n"
        f"💰 <b>Paid:</b> ₹{amount:.2f}\n"
        f"💳 <b>Wallet:</b> ₹{wallet_balance:.2f}\n"
        f"🔑 <b>Key:</b> <code>{api_key}</code>\n"
        f"⏰ {now_utc().strftime('%d %b %Y · %H:%M UTC')}"
    )
    try: _tg_send(ch, text)
    except Exception: pass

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
            prices = [float(p.get(k) or 0) for k in ("price_1d","price_1w","price_1m","price_3m","price_lt")]
            nz = [x for x in prices if x > 0]
            if nz:
                min_p = min(nz)
                if is_res:
                    min_p = min_p * 0.5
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
    if not p: return back_kb("shop")
    user = db_one("SELECT * FROM users WHERE tg_id=?", (tg_id,)) if tg_id else None
    is_res = is_active_reseller(user)
    emo = _tool_emoji_from_endpoint(p.get("endpoints"))
    if p.get("maintenance"):
        return {"inline_keyboard": [
            [{"text": "🔧 API UNDER MAINTENANCE", "callback_data": "noop"}],
            [{"text": "🔙 BACK TO API SHOP", "callback_data": "shop"}],
            [{"text": "🏠 MAIN MENU", "callback_data": "menu"}]
        ]}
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
        price_rs = float(get_setting("reseller_price", "149"))
        kb.append([{"text": f"⭐ UPGRADE TO RESELLER — ₹{price_rs:.0f}", "callback_data": "reseller"}])
    kb.append([{"text": "🔙 BACK TO API SHOP", "callback_data": "shop"}])
    kb.append([{"text": "🏠 MAIN MENU", "callback_data": "menu"}])
    return {"inline_keyboard": kb}

def admin_menu_kb():
    return {"inline_keyboard": [
        [{"text": "📊 STATISTICS", "callback_data": "adm_stats"}],
        [{"text": "📦 ALL PRODUCTS (41)", "callback_data": "adm_products"}],
        [{"text": "⚡ APPLY ALL DEFAULT PRICES (1 CLICK)", "callback_data": "adm_apply_prices"}],
        [{"text": "👥 USERS", "callback_data": "adm_users"}, {"text": "💼 RESELLERS", "callback_data": "adm_resellers"}],
        [{"text": "📢 BROADCAST", "callback_data": "adm_broadcast"}, {"text": "🎬 TUTORIALS", "callback_data": "adm_tutorials"}],
        [{"text": "⚙️ SETTINGS", "callback_data": "adm_settings"}, {"text": "🔧 GLOBAL MAINTENANCE", "callback_data": "adm_maint"}],
        [{"text": "❌ CLOSE PANEL", "callback_data": "adm_close"}],
    ]}

# ============================================================
#              TEXTS
# ============================================================
WELCOME_TEXT = (
    "🏛️ <b>SHAYAN_EXPLORER · API MARKETPLACE</b>\n"
    "━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
    "⚡ <b>Premium OSINT API Store</b>\n"
    f"📡 <b>{TOTAL_TOOLS} Premium APIs Available</b>\n"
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
#              USER VIEWS
# ============================================================
def show_profile(chat_id, message_id, tg_id):
    u = ensure_user(tg_id)
    if not u: return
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
    _tg_edit(chat_id, message_id, text, back_kb("menu"))

def show_orders(chat_id, message_id, tg_id):
    orders = db_fetch("SELECT * FROM orders WHERE tg_id=? ORDER BY id DESC LIMIT 10", (tg_id,))
    if not orders:
        _tg_edit(chat_id, message_id,
                 "📦 <b>MY ORDERS</b>\n━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n🛒 You haven't purchased any API yet.",
                 {"inline_keyboard": [
                     [{"text": "🛍️ API SHOP", "callback_data": "shop"}],
                     [{"text": "🏠 MAIN MENU", "callback_data": "menu"}]
                 ]}); return
    lines = ["📦 <b>MY ORDERS</b>", "━━━━━━━━━━━━━━━━━━━━━━━━━━"]
    kb = []
    for o in orders:
        exp = parse_iso(o["expires_at"])
        exp_s = exp.strftime("%d %b %Y") if exp else "♾ Lifetime"
        is_exp = (exp and now_utc() >= exp)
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
                row.append({"text": f"⏸ STOP API", "callback_data": f"order_stop_{o['id']}"})
            else:
                row.append({"text": f"▶️ START API", "callback_data": f"order_start_{o['id']}"})
        kb.append(row)
    kb.append([{"text": "🏠 MAIN MENU", "callback_data": "menu"}])
    _tg_edit(chat_id, message_id, "\n".join(lines), {"inline_keyboard": kb})

def show_wallet(chat_id, message_id, tg_id):
    u = ensure_user(tg_id)
    total_dep = db_one("SELECT COALESCE(SUM(amount),0) s FROM wallet_txns WHERE tg_id=? AND type='add' AND status='success'", (tg_id,))["s"]
    total_spend = db_one("SELECT COALESCE(SUM(amount),0) s FROM wallet_txns WHERE tg_id=? AND type='deduct' AND status='success'", (tg_id,))["s"]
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
    _tg_edit(chat_id, message_id, text, {"inline_keyboard": [
        [{"text": "💳 ADD FUND", "callback_data": "addfund"}],
        [{"text": "📜 WALLET HISTORY", "callback_data": "wallet_history"}],
        [{"text": "🏠 MAIN MENU", "callback_data": "menu"}]
    ]})

def show_wallet_history(chat_id, message_id, tg_id):
    txns = db_fetch("SELECT * FROM wallet_txns WHERE tg_id=? ORDER BY id DESC LIMIT 20", (tg_id,))
    if not txns:
        _tg_edit(chat_id, message_id, "📜 <b>WALLET HISTORY</b>\n\n📭 No transactions yet.", back_kb("wallet")); return
    lines = ["📜 <b>WALLET HISTORY</b>", "━━━━━━━━━━━━━━━━━━━━━━━━━━"]
    for t in txns:
        emoji = "📥" if t["type"] == "add" else "📤"
        st = {"success": "✅", "pending": "⏳", "failed": "❌"}.get(t["status"], "❓")
        amt_s = f"+₹{t['amount']:.2f}" if t["type"] == "add" else f"-₹{t['amount']:.2f}"
        lines.append(f"\n{emoji} {st} <b>{amt_s}</b> · {t['description']}\n   ⏰ {t['created_at'][:16].replace('T',' ')}")
    _tg_edit(chat_id, message_id, "\n".join(lines), back_kb("wallet"))

def show_support(chat_id, message_id):
    sup = get_support_username()
    text = (
        f"🆘 <b>HELP &amp; SUPPORT</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"💬 Our support team is available 24/7.\n\n"
        f"📞 <b>Support Username:</b> @{sup}\n\n"
        f"👇 <b>Tap below to start a chat:</b>"
    )
    _tg_edit(chat_id, message_id, text, {"inline_keyboard": [
        [{"text": "💬 CONTACT SUPPORT", "url": f"https://t.me/{sup}"}],
        [{"text": "🏠 MAIN MENU", "callback_data": "menu"}]
    ]})

def show_tutorial(chat_id, message_id):
    rows = db_fetch("SELECT * FROM tutorials ORDER BY id DESC LIMIT 5")
    if not rows:
        _tg_edit(chat_id, message_id,
                 "🎬 <b>PURCHASE TUTORIALS</b>\n\n📭 No tutorial uploaded yet.",
                 back_kb("menu")); return
    _tg_edit(chat_id, message_id,
             "🎬 <b>PURCHASE TUTORIALS</b>\n━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n📺 Watch below:",
             back_kb("menu"))
    for r in rows[:3]:
        try: _tg_video(chat_id, r["file_id"], caption=f"🎬 <b>{r['title']}</b>")
        except Exception: pass

def show_reseller(chat_id, message_id, tg_id):
    u = ensure_user(tg_id)
    if not u: return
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
        kb = {"inline_keyboard": [[{"text": "🛍️ API SHOP", "callback_data": "shop"}],
                                   [{"text": "🏠 MAIN MENU", "callback_data": "menu"}]]}
    else:
        price = float(get_setting("reseller_price", "149"))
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
        kb = {"inline_keyboard": [
            [{"text": f"⭐ UPGRADE TO RESELLER — ₹{price:.0f}", "callback_data": "reseller_apply"}],
            [{"text": "🏠 MAIN MENU", "callback_data": "menu"}]
        ]}
    _tg_edit(chat_id, message_id, text, kb)

def handle_reseller_apply(chat_id, message_id, tg_id):
    u = ensure_user(tg_id)
    if not u: return
    if is_active_reseller(u):
        _tg_answer_cb(message_id, "Already an active reseller!", True); return
    price = float(get_setting("reseller_price", "149"))
    if u["wallet"] < price:
        _tg_answer_cb(message_id, "Insufficient balance", True)
        _tg_edit(chat_id, message_id,
                 f"❌ <b>Insufficient Balance</b>\n\n💰 Wallet: ₹{u['wallet']:.2f}\n💳 Required: ₹{price:.0f}",
                 {"inline_keyboard": [[{"text": "💳 ADD FUND", "callback_data": "addfund"}],
                                       [{"text": "🔙 BACK", "callback_data": "reseller"}]]})
        return

    new_bal = round(u["wallet"] - price, 2)
    expires_at = iso(now_utc() + timedelta(days=30))
    db_write("UPDATE users SET wallet=?, reseller_status='approved', reseller_expires_at=? WHERE tg_id=?",
             (new_bal, expires_at, tg_id))
    db_write("INSERT INTO wallet_txns(tg_id,amount,type,status,description,created_at) VALUES (?,?,?,?,?,?)",
             (tg_id, price, "deduct", "success", "Reseller monthly fee (30 days)", iso(now_utc())))

    exp_s = parse_iso(expires_at).strftime("%d %b %Y · %H:%M UTC")
    admin_chat = get_bot_chat()
    if admin_chat:
        _tg_send(admin_chat,
                 f"💼 <b>NEW RESELLER PURCHASED (AUTO-APPROVED)</b>\n"
                 f"━━━━━━━━━━━━━━━━━━━━━━\n\n"
                 f"👤 <b>User:</b> @{u['username'] or 'N/A'}\n"
                 f"🆔 <b>TG ID:</b> <code>{tg_id}</code>\n"
                 f"💰 <b>Paid:</b> ₹{price:.0f}\n"
                 f"📅 <b>Valid Till:</b> {exp_s}\n\n"
                 f"👉 Admin Panel → Resellers to manage/remove.")

    _tg_edit(chat_id, message_id,
             f"🎉 <b>RESELLER ACTIVATED!</b>\n"
             f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
             f"✅ <b>50% OFF unlocked automatically!</b>\n"
             f"💰 <b>New Wallet Balance:</b> ₹{new_bal:.2f}\n"
             f"📅 <b>Valid For:</b> 30 Days (till {exp_s})\n\n"
             f"💡 Open <b>🛍️ API SHOP</b> — discounted half prices are now active!",
             {"inline_keyboard": [
                 [{"text": "🛍️ API SHOP (50% OFF)", "callback_data": "shop"}],
                 [{"text": "🏠 MAIN MENU", "callback_data": "menu"}]
             ]})

# ============================================================
#              BUY FLOW
# ============================================================
PLAN_DAYS = {"1d": 1, "1w": 7, "1m": 30, "3m": 90, "lt": 36500}
PLAN_LABEL = {"1d": "📅 1 Day", "1w": "🗓 1 Week", "1m": "📆 1 Month", "3m": "🗓 3 Months", "lt": "♾ Lifetime"}

def start_buy(chat_id, message_id, cb_id, tg_id, pid, plan):
    p = db_one("SELECT * FROM api_products WHERE id=?", (pid,))
    if not p:
        _tg_answer_cb(cb_id, "Product not found", True); return
    if p.get("maintenance"):
        _tg_answer_cb(cb_id, "🔧 Under maintenance", True)
        _tg_edit(chat_id, message_id,
                 f"🔧 <b>{p['name']}</b>\n\n⚠️ This API is currently <b>under maintenance</b>.",
                 back_kb("shop")); return
    price_map = {"1d": p["price_1d"], "1w": p["price_1w"], "1m": p["price_1m"],
                 "3m": p["price_3m"], "lt": p["price_lt"]}
    price = float(price_map.get(plan, 0) or 0)
    if price <= 0:
        _tg_answer_cb(cb_id, "This plan is unavailable", True); return

    user = ensure_user(tg_id)
    if not user:
        _tg_answer_cb(cb_id, "User error", True); return
    is_res = is_active_reseller(user)
    final_price = round(price * 0.5 if is_res else price, 2)
    if user["wallet"] < final_price:
        _tg_answer_cb(cb_id, "Insufficient balance", True)
        _tg_edit(chat_id, message_id,
                 f"❌ <b>Insufficient Wallet Balance</b>\n"
                 f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
                 f"💰 Your balance: <b>₹{user['wallet']:.2f}</b>\n"
                 f"🛒 Required: <b>₹{final_price:.2f}</b>\n\n"
                 f"➡️ Please add funds first.",
                 {"inline_keyboard": [
                     [{"text": "💳 ADD FUND", "callback_data": "addfund"}],
                     [{"text": "🏠 MAIN MENU", "callback_data": "menu"}]
                 ]}); return

    TG_STATE[tg_id] = {"step": "awaiting_buy_name",
                       "data": {"pid": pid, "plan": plan, "price": final_price, "is_reseller": is_res}}
    _tg_answer_cb(cb_id)
    _tg_edit(chat_id, message_id,
             f"✏️ <b>ENTER YOUR KEY NAME / OWNER (BY) NAME</b>\n"
             f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
             f"📦 <b>API:</b> {p['name']}\n"
             f"📅 <b>Plan:</b> {PLAN_LABEL[plan]}\n"
             f"💰 <b>Price to Pay:</b> ₹{final_price:.2f}{' (50% Reseller OFF)' if is_res else ''}\n\n"
             f"📝 <b>Please type the name you want on the API key / owner (by):</b>\n"
             f"<i>Example: <code>Shayan</code> or <code>MyStore</code></i>",
             {"inline_keyboard": [[{"text": "❌ CANCEL", "callback_data": f"product_{pid}"}]]})

def complete_buy_with_name(chat_id, tg_id, custom_name):
    state = TG_STATE.get(tg_id)
    if not state or state.get("step") != "awaiting_buy_name": return
    TG_STATE.pop(tg_id, None)
    data = state["data"]
    pid = data["pid"]; plan = data["plan"]; final_price = data["price"]
    custom_name = (custom_name or "").strip()[:40] or "SHAYAN_EXPLORER"

    p = db_one("SELECT * FROM api_products WHERE id=?", (pid,))
    if not p:
        _tg_send(chat_id, "❌ Product not found"); return
    if p.get("maintenance"):
        _tg_send(chat_id, "🔧 API is under maintenance"); return

    user = ensure_user(tg_id)
    if not user or user["wallet"] < final_price:
        _tg_send(chat_id, "❌ Insufficient wallet balance."); return

    new_balance = round(user["wallet"] - final_price, 2)
    db_write("UPDATE users SET wallet=? WHERE tg_id=?", (new_balance, tg_id))
    db_write("INSERT INTO wallet_txns(tg_id,amount,type,status,description,created_at) VALUES (?,?,?,?,?,?)",
             (tg_id, final_price, "deduct", "success", f"Purchase: {p['name']} ({PLAN_LABEL[plan]})", iso(now_utc())))

    key = "FT-" + secrets.token_hex(10).upper()
    days = PLAN_DAYS[plan]
    expires_at = iso(now_utc() + timedelta(days=days)) if plan != "lt" else None
    tools_val = p["endpoints"] if p.get("endpoints") else "all"

    db_write("INSERT INTO api_keys(key,name,by_name,tools,created_at,expires_at,req_limit,req_count,status,price,note) VALUES (?,?,?,?,?,?,5000,0,'active',?,?)",
             (key, custom_name, custom_name, tools_val,
              iso(now_utc()), expires_at, final_price,
              f"Marketplace order · {p['name']} ({PLAN_LABEL[plan]}) · by {custom_name}"))
    db_write("INSERT INTO orders(tg_id,product_id,product_name,plan,amount,api_key,expires_at,status,created_at) VALUES (?,?,?,?,?,?,?,'active',?)",
             (tg_id, pid, p["name"], plan, final_price, key, expires_at, iso(now_utc())))
    notify_channel(tg_id, user.get("username", ""), p["name"], final_price, new_balance, key)

    exp_str = parse_iso(expires_at).strftime("%d %b %Y · %H:%M UTC") if expires_at else "♾ Lifetime"
    ep_urls = format_endpoints(p)
    ep_html = "\n".join(f"🔗 <code>{u}</code>" for u in ep_urls)
    reseller_note = "\n🎉 <b>Reseller 50% discount applied!</b>" if data.get("is_reseller") else ""

    kb = [
        [{"text": "📋 COPY API KEY", "copy_text": {"text": key}}],
    ]
    for i, u in enumerate(ep_urls[:2]):
        kb.append([{"text": f"📋 COPY ENDPOINT #{i+1}", "copy_text": {"text": u}}])
    kb.append([{"text": "📦 MY ORDERS", "callback_data": "orders"},
               {"text": "🏠 MAIN MENU", "callback_data": "menu"}])

    _tg_send(chat_id,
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
             {"inline_keyboard": kb})

# ============================================================
#              ADD FUND · FamPay Gateway + QR Logo Center
# ============================================================
def start_addfund(chat_id, message_id, cb_id, tg_id):
    TG_STATE[tg_id] = {"step": "awaiting_fund_amount"}
    _tg_answer_cb(cb_id)
    _tg_edit(chat_id, message_id,
             "💳 <b>ADD FUND TO WALLET (FamPay UPI)</b>\n"
             "━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
             "💵 <b>Enter amount in ₹</b> (minimum ₹1)\n\n"
             "📝 Example: <code>100</code>\n\n"
             "💡 <i>You'll get a UPI QR code to scan.</i>",
             {"inline_keyboard": [[{"text": "❌ CANCEL", "callback_data": "menu"}]]})

def handle_fund_amount(chat_id, tg_id, text):
    try:
        amt = float(text.replace("₹", "").replace(",", "").strip())
    except Exception:
        _tg_send(chat_id, "❌ Invalid amount. Send a number like <code>100</code>.")
        return
    if amt < 1:
        _tg_send(chat_id, "❌ Minimum amount is ₹1."); return
    if amt > 100000:
        _tg_send(chat_id, "❌ Maximum amount is ₹100000."); return

    TG_STATE.pop(tg_id, None)
    loading = _tg_send(chat_id, f"⏳ Generating FamPay UPI QR for ₹{amt:.2f}...")

    order_data = fampay_create_order(amt, tg_id, customer_name=f"User {tg_id}")
    if "error" in order_data:
        if loading and loading.get("ok"): _tg_delete(chat_id, loading["result"]["message_id"])
        _tg_send(chat_id, f"❌ <b>FamPay error</b>\n\n{order_data['error']}")
        return
    if "qr_url" not in order_data and "checkout_url" not in order_data:
        if loading and loading.get("ok"): _tg_delete(chat_id, loading["result"]["message_id"])
        _tg_send(chat_id, "❌ Invalid response from FamPay.")
        return

    order_id = order_data.get("order_id") or secrets.token_hex(8)
    checkout_url = order_data.get("checkout_url", "")
    qr_url_raw = order_data.get("qr_url", "")
    payable = order_data.get("payable_amount", amt)

    db_write("INSERT INTO wallet_txns(tg_id,amount,type,status,fampay_order_id,description,created_at) VALUES (?,?,?,?,?,?,?)",
             (tg_id, amt, "add", "pending", order_id, f"Wallet top-up ₹{amt}", iso(now_utc())))

    # Build QR PNG (with center logo if uploaded)
    qr_png_bytes = build_qr_with_logo(order_data, amt)

    if loading and loading.get("ok"): _tg_delete(chat_id, loading["result"]["message_id"])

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
    if qr_url_raw and qr_url_raw.startswith("http"):
        kb.append([{"text": "📋 COPY QR LINK", "copy_text": {"text": qr_url_raw}}])
    kb.append([{"text": "❌ CANCEL", "callback_data": "menu"}])

    msg = None
    if qr_png_bytes:
        msg = _tg_send_photo_bytes(chat_id, qr_png_bytes, "fampay_qr.png", caption=caption,
                                   reply_markup={"inline_keyboard": kb})
    elif qr_url_raw.startswith("http"):
        msg = _tg_photo(chat_id, qr_url_raw, caption=caption, reply_markup={"inline_keyboard": kb})

    if not msg or not msg.get("ok"):
        fallback_text = f"💳 <b>Pay ₹{payable}</b>\n\n"
        if checkout_url: fallback_text += f"🔗 {checkout_url}\n"
        if qr_url_raw: fallback_text += f"🖼 QR: {qr_url_raw}\n"
        msg = _tg_send(chat_id, fallback_text, {"inline_keyboard": kb})
        if not msg or not msg.get("ok"):
            _tg_send(chat_id, "❌ Could not send payment info.")
            return

    sent_mid = msg["result"]["message_id"]
    threading.Thread(target=poll_fampay_order,
                     args=(chat_id, sent_mid, order_id, amt, tg_id), daemon=True).start()

def poll_fampay_order(chat_id, message_id, order_id, amount, tg_id):
    for _ in range(100):
        time.sleep(3)
        res = fampay_check_order(order_id)
        if "error" in res: continue
        status = res.get("status", "")
        if status == "success":
            data = res.get("data", {})
            paid_amt = float(data.get("amount", amount))
            u = ensure_user(tg_id)
            new_bal = round((u["wallet"] if u else 0) + paid_amt, 2)
            db_write("UPDATE users SET wallet=? WHERE tg_id=?", (new_bal, tg_id))
            db_write("UPDATE wallet_txns SET status='success', razorpay_payment_id=? WHERE fampay_order_id=?",
                     (data.get("transaction_id", ""), order_id))
            try: _tg_delete(chat_id, message_id)
            except Exception: pass
            _tg_send(chat_id,
                     f"✅ <b>Congratulations! Payment Done!</b>\n"
                     f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
                     f"💰 <b>Added to Wallet:</b> ₹{paid_amt:.2f}\n"
                     f"💳 <b>New Balance:</b> ₹{new_bal:.2f}\n"
                     f"🧾 <b>UTR:</b> <code>{data.get('utr','')}</code>\n\n"
                     f"🎉 Your ₹{paid_amt:.2f} has been added to your fund!",
                     {"inline_keyboard": [
                         [{"text": "🛍️ API SHOP", "callback_data": "shop"}],
                         [{"text": "🏠 MAIN MENU", "callback_data": "menu"}]
                     ]})
            return
        if status == "expired":
            break
    db_write("UPDATE wallet_txns SET status='failed' WHERE fampay_order_id=?", (order_id,))
    try: _tg_delete(chat_id, message_id)
    except Exception: pass
    _tg_send(chat_id, "⏰ <b>Payment timeout.</b>\n\n💡 Try again with a fresh QR.",
             {"inline_keyboard": [
                 [{"text": "💳 ADD FUND", "callback_data": "addfund"}],
                 [{"text": "🏠 MAIN MENU", "callback_data": "menu"}]
             ]})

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
    if new: _tg_send(chat_id, text, admin_menu_kb())
    else: _tg_edit(chat_id, message_id, text, admin_menu_kb())

def show_admin_stats(chat_id, message_id):
    total_keys = db_one("SELECT COUNT(*) c FROM api_keys")["c"]
    active_keys = db_one("SELECT COUNT(*) c FROM api_keys WHERE status='active'")["c"]
    total_users = db_one("SELECT COUNT(*) c FROM users")["c"]
    total_orders = db_one("SELECT COUNT(*) c FROM orders")["c"]
    total_rev = db_one("SELECT COALESCE(SUM(amount),0) s FROM orders")["s"]
    today = now_utc().date().isoformat()
    today_orders = db_one("SELECT COUNT(*) c FROM orders WHERE substr(created_at,1,10)=?", (today,))["c"]
    today_rev = db_one("SELECT COALESCE(SUM(amount),0) s FROM orders WHERE substr(created_at,1,10)=?", (today,))["s"]
    total_dep = db_one("SELECT COALESCE(SUM(amount),0) s FROM wallet_txns WHERE type='add' AND status='success'")["s"]
    total_res = db_one("SELECT COUNT(*) c FROM users WHERE reseller_status='approved'")["c"]
    pend_res = db_one("SELECT COUNT(*) c FROM users WHERE reseller_status='pending'")["c"]
    maint = "🔧 ON" if is_maintenance() else "🟢 OFF"
    text = (
        f"📊 <b>ADMIN STATISTICS</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"👥 <b>Total Users:</b> {total_users}\n"
        f"📦 <b>Total Orders:</b> {total_orders}\n"
        f"💰 <b>Total Revenue:</b> ₹{total_rev:.2f}\n"
        f"💳 <b>Wallet Deposits:</b> ₹{total_dep:.2f}\n\n"
        f"📅 <b>Today Orders:</b> {today_orders}\n"
        f"💵 <b>Today Revenue:</b> ₹{today_rev:.2f}\n\n"
        f"🔑 <b>Total Keys:</b> {total_keys}\n"
        f"🟢 <b>Active Keys:</b> {active_keys}\n"
        f"💼 <b>Resellers:</b> {total_res} ({pend_res} pending)\n"
        f"🔧 <b>Maintenance:</b> {maint}"
    )
    _tg_edit(chat_id, message_id, text, {"inline_keyboard": [
        [{"text": "🔄 REFRESH", "callback_data": "adm_stats"}],
        [{"text": "🔐 ADMIN MENU", "callback_data": "adm_menu"}]
    ]})

def show_admin_users(chat_id, message_id):
    users = db_fetch("SELECT * FROM users ORDER BY id DESC LIMIT 50")
    if not users:
        _tg_edit(chat_id, message_id, "👥 <b>USERS</b>\n\nNo users yet.",
                 {"inline_keyboard": [[{"text": "🔐 ADMIN MENU", "callback_data": "adm_menu"}]]}); return
    lines = [f"👥 <b>USERS ({len(users)})</b>", "━━━━━━━━━━━━━━━━━━━━━━━━━━"]
    kb = []
    row = []
    for u in users:
        lines.append(f"🆔 <code>{u['tg_id']}</code> · @{u['username'] or 'N/A'} · 💰 ₹{u['wallet']:.2f}")
        row.append({"text": f"👤 {u['username'] or u['tg_id']} · ₹{u['wallet']:.0f}", "callback_data": f"adm_user_{u['tg_id']}"})
        if len(row) == 2:
            kb.append(row); row = []
    if row: kb.append(row)
    kb.append([{"text": "🔐 ADMIN MENU", "callback_data": "adm_menu"}])
    _tg_edit(chat_id, message_id, "\n".join(lines), {"inline_keyboard": kb})

def show_admin_user(chat_id, message_id, uid):
    u = db_one("SELECT * FROM users WHERE tg_id=?", (uid,))
    if not u:
        _tg_edit(chat_id, message_id, "❌ User not found", {"inline_keyboard": [[{"text": "🔐 ADMIN MENU", "callback_data": "adm_menu"}]]}); return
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
        _tg_edit(chat_id, message_id, "❌ User not found", back_kb("adm_menu")); return
    TG_STATE[tg_id] = {"step": f"adm_{action}fund_amount", "data": {"uid": uid}}
    emoji = "➕" if action == "add" else "➖"
    _tg_edit(chat_id, message_id,
             f"{emoji} <b>{'ADD' if action=='add' else 'REMOVE'} FUND</b>\n"
             f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
             f"👤 <b>User:</b> @{u['username'] or uid}\n"
             f"💰 <b>Current wallet:</b> ₹{u['wallet']:.2f}\n\n"
             f"💵 <b>Send the amount (₹):</b>",
             {"inline_keyboard": [[{"text": "❌ CANCEL", "callback_data": f"adm_user_{uid}"}]]})

def show_admin_products(chat_id, message_id):
    products = db_fetch("SELECT * FROM api_products ORDER BY id")
    if not products:
        _tg_edit(chat_id, message_id,
                 "📦 <b>ALL PRODUCTS</b>\n\nNo products yet.",
                 {"inline_keyboard": [[{"text": "🔐 ADMIN MENU", "callback_data": "adm_menu"}]]}); return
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
        _tg_edit(chat_id, message_id, "❌ Product not found", back_kb("adm_products")); return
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
        [{"text": "🔐 ADMIN MENU", "callback_data": "adm_menu"}]
    ]
    _tg_edit(chat_id, message_id, text, {"inline_keyboard": kb})

def admin_toggle_product_maint(chat_id, message_id, pid):
    p = db_one("SELECT * FROM api_products WHERE id=?", (pid,))
    if not p: return
    new_val = 0 if p.get("maintenance") else 1
    db_write("UPDATE api_products SET maintenance=? WHERE id=?", (new_val, pid))
    show_admin_product(chat_id, message_id, pid)

def admin_toggle_product_status(chat_id, message_id, pid):
    p = db_one("SELECT * FROM api_products WHERE id=?", (pid,))
    if not p: return
    new_val = "inactive" if p["status"] == "active" else "active"
    db_write("UPDATE api_products SET status=? WHERE id=?", (new_val, pid))
    show_admin_product(chat_id, message_id, pid)

def admin_delete_product(chat_id, message_id, pid):
    db_write("DELETE FROM api_products WHERE id=?", (pid,))
    show_admin_products(chat_id, message_id)

def prompt_product_price(chat_id, message_id, tg_id, pid):
    TG_STATE[tg_id] = {"step": "adm_editprice", "data": {"pid": pid}}
    _tg_edit(chat_id, message_id,
             "💲 <b>EDIT PRODUCT PRICES</b>\n"
             "━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
             "📝 <b>Send prices</b> in format:\n"
             "<code>1d=15 1w=50 1m=120 3m=300 lt=900</code>\n\n"
             "💡 Example: <code>1w=50 1m=120 3m=300 lt=900</code>\n"
             "🎯 Use <code>0</code> to hide a plan.",
             {"inline_keyboard": [[{"text": "❌ CANCEL", "callback_data": f"adm_prod_{pid}"}]]})

def _process_product_price(chat_id, pid, text):
    p = db_one("SELECT * FROM api_products WHERE id=?", (pid,))
    if not p:
        _tg_send(chat_id, "❌ Product not found"); return
    updates = {}
    for token in text.split():
        if "=" not in token: continue
        k, v = token.split("=", 1)
        k = k.strip().lower()
        try: v = float(v)
        except: continue
        if k in ("1d", "1day"): updates["price_1d"] = v
        elif k in ("1w", "1week"): updates["price_1w"] = v
        elif k in ("1m", "1month"): updates["price_1m"] = v
        elif k in ("3m", "3months"): updates["price_3m"] = v
        elif k in ("lt", "lifetime"): updates["price_lt"] = v
    if not updates:
        _tg_send(chat_id, "❌ Invalid format. Send like <code>1w=50 1m=120 3m=300 lt=900</code>"); return
    sets = ", ".join(f"{k}=?" for k in updates)
    db_write(f"UPDATE api_products SET {sets} WHERE id=?", tuple(updates.values()) + (pid,))
    _tg_send(chat_id, "✅ <b>Prices updated!</b>\n\n" + "\n".join(f"   {k}: ₹{v:.0f}" for k, v in updates.items()))

def show_admin_resellers(chat_id, message_id):
    rows = db_fetch("SELECT * FROM users WHERE reseller_status='approved' ORDER BY id DESC")
    if not rows:
        _tg_edit(chat_id, message_id, "💼 <b>ACTIVE RESELLERS</b>\n\n📭 No active resellers.",
                 {"inline_keyboard": [[{"text": "🔐 ADMIN MENU", "callback_data": "adm_menu"}]]}); return
    lines = ["💼 <b>ACTIVE RESELLERS</b>", "━━━━━━━━━━━━━━━━━━━━━━━━━━"]
    kb = []
    for u in rows:
        exp = parse_iso(u.get("reseller_expires_at"))
        exp_s = exp.strftime("%d %b %Y") if exp else "—"
        status = "🟢 ACTIVE" if is_active_reseller(u) else "🔴 EXPIRED"
        lines.append(f"\n👤 @{u['username'] or 'N/A'} · 🆔 <code>{u['tg_id']}</code>\n   {status} · Exp: {exp_s}")
        if u["reseller_status"] == "approved":
            kb.append([{"text": f"❌ REMOVE RESELLER @{u['username'] or u['tg_id']}", "callback_data": f"adm_res_remove_{u['tg_id']}"}])
    kb.append([{"text": "🔐 ADMIN MENU", "callback_data": "adm_menu"}])
    _tg_edit(chat_id, message_id, "\n".join(lines), {"inline_keyboard": kb})

def admin_remove_reseller(chat_id, message_id, uid):
    db_write("UPDATE users SET reseller_status='none', reseller_expires_at=NULL WHERE tg_id=?", (uid,))
    try:
        _tg_send(uid,
                 "⚠️ <b>Your Reseller Status has been removed by Admin.</b>\n\n"
                 "You will now see normal API prices.")
    except Exception: pass
    show_admin_resellers(chat_id, message_id)

def prompt_admin_broadcast(chat_id, message_id, tg_id):
    TG_STATE[tg_id] = {"step": "adm_broadcast"}
    _tg_edit(chat_id, message_id,
             "📢 <b>BROADCAST MESSAGE</b>\n"
             "━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
             "📝 <b>Send the message text</b> to broadcast to all users:",
             {"inline_keyboard": [[{"text": "❌ CANCEL", "callback_data": "adm_menu"}]]})

def _process_admin_broadcast(chat_id, text):
    users = db_fetch("SELECT tg_id FROM users")
    sent = 0; failed = 0
    for u in users:
        try:
            r = _tg_send(u["tg_id"], text)
            if r and r.get("ok"): sent += 1
            else: failed += 1
        except Exception: failed += 1
        time.sleep(0.05)
    _tg_send(chat_id, f"✅ <b>Broadcast done</b>\n\n📤 Sent: {sent}\n❌ Failed: {failed}",
             {"inline_keyboard": [[{"text": "🔐 ADMIN MENU", "callback_data": "adm_menu"}]]})

def show_admin_tutorials(chat_id, message_id):
    rows = db_fetch("SELECT * FROM tutorials ORDER BY id DESC")
    if not rows:
        _tg_edit(chat_id, message_id,
                 "🎬 <b>TUTORIALS</b>\n\n📭 No tutorial videos.\n\n💡 Send a video while in admin chat to upload.",
                 {"inline_keyboard": [[{"text": "🔐 ADMIN MENU", "callback_data": "adm_menu"}]]}); return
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
    logo_status = "✅ Uploaded" if get_qr_logo_b64() else "➖ Not set"
    text = (
        f"⚙️ <b>SETTINGS</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"🔧 <b>Maintenance:</b> {'🔴 ON' if is_maintenance() else '🟢 OFF'}\n"
        f"💼 <b>Reseller Price:</b> ₹{get_setting('reseller_price','149')}\n"
        f"🆘 <b>Support:</b> @{get_support_username()}\n"
        f"📢 <b>Channel:</b> {get_channel_id() or 'Not set'}\n"
        f"💳 <b>FamPay:</b> ✅ Configured\n"
        f"🖼️ <b>QR Center Logo:</b> {logo_status}\n\n"
        f"💡 <i>Use web admin panel for QR logo upload/remove, FamPay key and bot token.</i>"
    )
    _tg_edit(chat_id, message_id, text, {"inline_keyboard": [
        [{"text": "🔧 TOGGLE MAINTENANCE", "callback_data": "adm_maint"}],
        [{"text": "🔐 ADMIN MENU", "callback_data": "adm_menu"}]
    ]})

def admin_toggle_maint(chat_id, message_id):
    new_val = "0" if is_maintenance() else "1"
    set_setting("maintenance_mode", new_val)
    _tg_edit(chat_id, message_id,
             f"🔧 <b>Maintenance Mode:</b> {'🔴 ON' if new_val == '1' else '🟢 OFF'}",
             {"inline_keyboard": [[{"text": "🔐 ADMIN MENU", "callback_data": "adm_menu"}]]})

# ============================================================
#              MASTER UPDATE DISPATCHER
# ============================================================
def tg_handle_update(update):
    if "callback_query" in update:
        cb = update["callback_query"]
        chat = cb["message"]["chat"]; chat_id = chat["id"]
        message_id = cb["message"]["message_id"]
        data = cb["data"]; user = cb["from"]; tg_id = user["id"]
        ensure_user(tg_id, user.get("username", ""), user.get("first_name", ""))

        if is_maintenance() and not is_admin_user(chat_id):
            _tg_answer_cb(cb["id"], "🔧 Bot under maintenance", True)
            _tg_edit(chat_id, message_id, "🔧 <b>Bot is under maintenance.</b>\n\nPlease try again later.")
            return

        if data.startswith("adm_") and not is_admin_user(chat_id):
            _tg_answer_cb(cb["id"], "⛔ Admin only", True); return

        if data == "menu":
            _tg_answer_cb(cb["id"])
            _tg_edit(chat_id, message_id, WELCOME_TEXT, main_menu_kb(tg_id))
        elif data == "shop":
            _tg_answer_cb(cb["id"])
            user_row = ensure_user(tg_id)
            res_note = "\n🎉 <b>Reseller 50% OFF applied!</b>" if is_active_reseller(user_row) else ""
            _tg_edit(chat_id, message_id,
                     f"🛍️ <b>API SHOP</b>\n━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n📡 <b>{TOTAL_TOOLS} APIs Available — Pre-Priced</b>{res_note}\n👇 Select an API:",
                     shop_kb(tg_id))
        elif data == "profile":
            _tg_answer_cb(cb["id"]); show_profile(chat_id, message_id, tg_id)
        elif data == "orders":
            _tg_answer_cb(cb["id"]); show_orders(chat_id, message_id, tg_id)
        elif data == "wallet":
            _tg_answer_cb(cb["id"]); show_wallet(chat_id, message_id, tg_id)
        elif data == "wallet_history":
            _tg_answer_cb(cb["id"]); show_wallet_history(chat_id, message_id, tg_id)
        elif data == "addfund":
            start_addfund(chat_id, message_id, cb["id"], tg_id)
        elif data == "howto":
            _tg_answer_cb(cb["id"])
            _tg_edit(chat_id, message_id, HOWTO_TEXT, back_kb("menu"))
        elif data == "tutorial":
            _tg_answer_cb(cb["id"]); show_tutorial(chat_id, message_id)
        elif data == "support":
            _tg_answer_cb(cb["id"]); show_support(chat_id, message_id)
        elif data == "reseller":
            _tg_answer_cb(cb["id"]); show_reseller(chat_id, message_id, tg_id)
        elif data == "reseller_apply":
            _tg_answer_cb(cb["id"]); handle_reseller_apply(chat_id, message_id, tg_id)
        elif data == "noop":
            _tg_answer_cb(cb["id"])
        elif data.startswith("order_stop_"):
            oid = int(data.split("_")[-1])
            o = db_one("SELECT * FROM orders WHERE id=? AND tg_id=?", (oid, tg_id))
            if o:
                db_write("UPDATE orders SET status='stopped' WHERE id=?", (oid,))
                db_write("UPDATE api_keys SET status='suspended' WHERE key=?", (o["api_key"],))
                _tg_answer_cb(cb["id"], "⏸ API Stopped", True)
                show_orders(chat_id, message_id, tg_id)
        elif data.startswith("order_start_"):
            oid = int(data.split("_")[-1])
            o = db_one("SELECT * FROM orders WHERE id=? AND tg_id=?", (oid, tg_id))
            if o:
                db_write("UPDATE orders SET status='active' WHERE id=?", (oid,))
                db_write("UPDATE api_keys SET status='active' WHERE key=?", (o["api_key"],))
                _tg_answer_cb(cb["id"], "▶️ API Restarted", True)
                show_orders(chat_id, message_id, tg_id)
        elif data.startswith("product_"):
            _tg_answer_cb(cb["id"])
            pid = int(data.split("_")[1])
            p = db_one("SELECT * FROM api_products WHERE id=?", (pid,))
            if not p: _tg_edit(chat_id, message_id, "Product not found", back_kb("shop")); return
            emo = _tool_emoji_from_endpoint(p.get("endpoints"))
            if p.get("maintenance"):
                _tg_edit(chat_id, message_id,
                         f"🔧 <b>{emo} {p['name']}</b>\n"
                         f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
                         f"⚠️ This API is currently <b>under maintenance</b>.\n\n"
                         f"Please try again later.",
                         back_kb("shop")); return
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
            start_buy(chat_id, message_id, cb["id"], tg_id, int(parts[1]), parts[2])
        elif data == "adm_menu":
            _tg_answer_cb(cb["id"]); show_admin_menu(chat_id, message_id, tg_id)
        elif data == "adm_stats":
            _tg_answer_cb(cb["id"]); show_admin_stats(chat_id, message_id)
        elif data == "adm_users":
            _tg_answer_cb(cb["id"]); show_admin_users(chat_id, message_id)
        elif data == "adm_products":
            _tg_answer_cb(cb["id"]); show_admin_products(chat_id, message_id)
        elif data == "adm_apply_prices":
            _tg_answer_cb(cb["id"], "Applying...")
            n = apply_default_prices(force=True)
            _tg_send(chat_id,
                     f"✅ <b>DEFAULT PRICES APPLIED</b>\n"
                     f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
                     f"📦 Updated: <b>{n}</b> APIs\n\n"
                     f"💵 1D · 1W · 1M · 3M · Lifetime set for all tiers.",
                     admin_menu_kb())
        elif data == "adm_resellers":
            _tg_answer_cb(cb["id"]); show_admin_resellers(chat_id, message_id)
        elif data.startswith("adm_res_remove_"):
            _tg_answer_cb(cb["id"]); admin_remove_reseller(chat_id, message_id, int(data.split("_")[-1]))
        elif data == "adm_wallet":
            _tg_answer_cb(cb["id"])
            _tg_edit(chat_id, message_id,
                     "💰 <b>WALLET MANAGEMENT</b>\n\n👉 Go to 👥 USERS → select user → Add/Remove Fund.",
                     {"inline_keyboard": [[{"text": "👥 USERS", "callback_data": "adm_users"}],
                                           [{"text": "🔐 ADMIN MENU", "callback_data": "adm_menu"}]]})
        elif data == "adm_broadcast":
            _tg_answer_cb(cb["id"]); prompt_admin_broadcast(chat_id, message_id, tg_id)
        elif data == "adm_tutorials":
            _tg_answer_cb(cb["id"]); show_admin_tutorials(chat_id, message_id)
        elif data == "adm_settings":
            _tg_answer_cb(cb["id"]); show_admin_settings(chat_id, message_id)
        elif data == "adm_maint":
            _tg_answer_cb(cb["id"]); admin_toggle_maint(chat_id, message_id)
        elif data == "adm_close":
            _tg_answer_cb(cb["id"]); _tg_delete(chat_id, message_id)
        elif data.startswith("adm_user_addfund_"):
            _tg_answer_cb(cb["id"])
            prompt_user_fund(chat_id, message_id, tg_id, int(data.split("_")[-1]), "add")
        elif data.startswith("adm_user_rmfund_"):
            _tg_answer_cb(cb["id"])
            prompt_user_fund(chat_id, message_id, tg_id, int(data.split("_")[-1]), "deduct")
        elif data.startswith("adm_user_"):
            _tg_answer_cb(cb["id"])
            show_admin_user(chat_id, message_id, int(data.split("_")[-1]))
        elif data.startswith("adm_prod_maint_"):
            _tg_answer_cb(cb["id"]); admin_toggle_product_maint(chat_id, message_id, int(data.split("_")[-1]))
        elif data.startswith("adm_prod_status_"):
            _tg_answer_cb(cb["id"]); admin_toggle_product_status(chat_id, message_id, int(data.split("_")[-1]))
        elif data.startswith("adm_prod_del_"):
            _tg_answer_cb(cb["id"]); admin_delete_product(chat_id, message_id, int(data.split("_")[-1]))
        elif data.startswith("adm_prod_price_"):
            _tg_answer_cb(cb["id"]); prompt_product_price(chat_id, message_id, tg_id, int(data.split("_")[-1]))
        elif data.startswith("adm_prod_"):
            _tg_answer_cb(cb["id"])
            show_admin_product(chat_id, message_id, int(data.split("_")[-1]))
        elif data.startswith("adm_tut_del_"):
            _tg_answer_cb(cb["id"]); admin_delete_tutorial(chat_id, message_id, int(data.split("_")[-1]))
        else:
            _tg_answer_cb(cb["id"])
        return

    msg = update.get("message") or update.get("edited_message")
    if not msg: return
    chat = msg.get("chat") or {}; chat_id = chat.get("id")
    text = (msg.get("text") or "").strip()
    user = msg.get("from") or {}; tg_id = user.get("id")
    if not chat_id or not tg_id: return
    ensure_user(tg_id, user.get("username", ""), user.get("first_name", ""))

    low = text.lower()
    if "@" in low: low = low.split("@")[0]

    if low == "/admin":
        if not is_admin_user(chat_id):
            _tg_send(chat_id, "⛔ <b>Admin only.</b>"); return
        show_admin_menu(chat_id, None, tg_id, new=True); return
    if low == "/generate_key" or low.startswith("/generate_key "):
        if not is_admin_user(chat_id): return
        parts = text.split()
        if len(parts) < 4:
            _tg_send(chat_id, "❗ Usage: <code>/generate_key [password] [username] [time]</code>"); return
        if parts[1] != ADMIN_PASS:
            _tg_send(chat_id, "❌ Wrong admin password."); return
        ok, m = _create_member(parts[2], "", parts[3])
        _tg_send(chat_id, m); return
    if low == "/listmembers" and is_admin_user(chat_id):
        rows = db_fetch("SELECT username,status,expires_at FROM members ORDER BY id DESC LIMIT 10")
        if not rows: _tg_send(chat_id, "No members yet."); return
        lines = ["👥 <b>Members:</b>"]
        for r in rows:
            exp = parse_iso(r["expires_at"]); exp_s = exp.strftime("%d %b %Y") if exp else "never"
            lines.append(f"• <code>{r['username']}</code> · {r['status']} · exp {exp_s}")
        _tg_send(chat_id, "\n".join(lines)); return
    if low == "/cancel":
        TG_STATE.pop(tg_id, None); _tg_send(chat_id, "❌ Cancelled."); return

    if low == "/start":
        if is_maintenance() and not is_admin_user(chat_id):
            _tg_send(chat_id, "🔧 <b>Bot is under maintenance.</b>"); return
        fire = _tg_send(chat_id, "🔥")
        time.sleep(1.2)
        if fire and fire.get("ok"):
            try: _tg_delete(chat_id, fire["result"]["message_id"])
            except Exception: pass
        _tg_send(chat_id, WELCOME_TEXT, main_menu_kb(tg_id))
        return
    if low in ("/menu", "/help"):
        if is_maintenance() and not is_admin_user(chat_id):
            _tg_send(chat_id, "🔧 <b>Bot is under maintenance.</b>"); return
        _tg_send(chat_id, WELCOME_TEXT, main_menu_kb(tg_id)); return

    if is_admin_user(chat_id) and msg.get("video"):
        file_id = msg["video"]["file_id"]
        caption = msg.get("caption") or "Purchase Tutorial"
        db_write("INSERT INTO tutorials(title,file_id,file_type,created_at) VALUES (?,?,?,?)",
                 (caption[:80], file_id, "video", iso(now_utc())))
        _tg_send(chat_id, "✅ <b>Tutorial video saved!</b>\n\n💡 Users can now see it in 🎬 PURCHASE TUTORIAL.")
        return

    state = TG_STATE.get(tg_id)
    if state:
        step = state.get("step", "")
        if step == "awaiting_fund_amount":
            handle_fund_amount(chat_id, tg_id, text); return
        if step == "awaiting_buy_name":
            complete_buy_with_name(chat_id, tg_id, text); return
        if step == "adm_addfund_amount":
            try: amt = float(text.replace("₹", "").strip())
            except: _tg_send(chat_id, "❌ Invalid amount"); return
            uid = state["data"]["uid"]
            u = db_one("SELECT * FROM users WHERE tg_id=?", (uid,))
            new_bal = round((u["wallet"] if u else 0) + amt, 2)
            db_write("UPDATE users SET wallet=? WHERE tg_id=?", (new_bal, uid))
            db_write("INSERT INTO wallet_txns(tg_id,amount,type,status,description,created_at) VALUES (?,?,?,?,?,?)",
                     (uid, amt, "add", "success", "Admin manual add", iso(now_utc())))
            try: _tg_send(uid, f"📥 <b>Wallet Credited</b>\n\n💰 +₹{amt:.2f}\n💳 Balance: ₹{new_bal:.2f}")
            except Exception: pass
            TG_STATE.pop(tg_id, None)
            _tg_send(chat_id, f"✅ <b>₹{amt:.2f} added</b>\n\n💳 New balance: ₹{new_bal:.2f}")
            return
        if step == "adm_deductfund_amount":
            try: amt = float(text.replace("₹", "").strip())
            except: _tg_send(chat_id, "❌ Invalid amount"); return
            uid = state["data"]["uid"]
            u = db_one("SELECT * FROM users WHERE tg_id=?", (uid,))
            new_bal = round(max(0, (u["wallet"] if u else 0) - amt), 2)
            db_write("UPDATE users SET wallet=? WHERE tg_id=?", (new_bal, uid))
            db_write("INSERT INTO wallet_txns(tg_id,amount,type,status,description,created_at) VALUES (?,?,?,?,?,?)",
                     (uid, amt, "deduct", "success", "Admin manual deduct", iso(now_utc())))
            try: _tg_send(uid, f"📤 <b>Wallet Debited</b>\n\n💰 -₹{amt:.2f}\n💳 Balance: ₹{new_bal:.2f}")
            except Exception: pass
            TG_STATE.pop(tg_id, None)
            _tg_send(chat_id, f"✅ <b>₹{amt:.2f} removed</b>\n\n💳 New balance: ₹{new_bal:.2f}")
            return
        if step == "adm_broadcast":
            TG_STATE.pop(tg_id, None)
            _process_admin_broadcast(chat_id, text); return
        if step == "adm_editprice":
            pid = state["data"]["pid"]
            TG_STATE.pop(tg_id, None)
            _process_product_price(chat_id, pid, text); return

    if is_maintenance() and not is_admin_user(chat_id):
        _tg_send(chat_id, "🔧 <b>Bot is under maintenance.</b>"); return
    _tg_send(chat_id, WELCOME_TEXT, main_menu_kb(tg_id))

# ============================================================
#              WEBHOOK + POLLER
# ============================================================
@app.route("/telegram/webhook", methods=["POST"])
def telegram_webhook():
    secret = get_bot_secret()
    if secret and request.headers.get("X-Telegram-Bot-Api-Secret-Token", "") != secret:
        return ("Unauthorized", 401)
    try: tg_handle_update(request.get_json(silent=True) or {})
    except Exception: pass
    return ("ok", 200)

def _bot_poller():
    global TG_OFFSET, TG_POLL_RUNNING
    time.sleep(2)
    token = get_bot_token()
    if not token:
        print("[bot] No token — poller NOT started."); return
    TG_POLL_RUNNING = True
    try:
        requests.post(f"https://api.telegram.org/bot{token}/deleteWebhook",
                      json={"drop_pending_updates": False}, timeout=10)
    except Exception: pass
    print(f"[bot] Polling started · token ...{token[-8:]}")
    while True:
        try:
            r = requests.get(
                f"https://api.telegram.org/bot{token}/getUpdates",
                params={"offset": TG_OFFSET, "timeout": 25, "allowed_updates": '["message","callback_query"]'},
                timeout=35)
            data = r.json()
            if not data.get("ok"):
                print(f"[bot] err: {data.get('description')}"); time.sleep(5); continue
            for upd in data.get("result", []):
                TG_OFFSET = max(TG_OFFSET, upd.get("update_id", 0) + 1)
                try: tg_handle_update(upd)
                except Exception as e: print(f"[bot] handle err: {e}")
        except requests.Timeout: continue
        except Exception as e:
            print(f"[bot] loop err: {e}"); time.sleep(5)

def start_bot_thread():
    if TG_POLL_RUNNING: return
    t = threading.Thread(target=_bot_poller, daemon=True, name="tg-poller")
    t.start()

# ============================================================
#              PROXY API
# ============================================================
@app.route("/api", defaults={"tool_id": ""}, methods=["GET", "POST"])
@app.route("/api/", defaults={"tool_id": ""}, methods=["GET", "POST"])
@app.route("/api/<path:tool_id>", methods=["GET", "POST"], strict_slashes=False)
def proxy(tool_id):
    tool_id = (tool_id or "").strip("/")
    t = TOOL_MAP.get(tool_id)
    if not t:
        return jsonify(
            ok=False,
            error="Unknown endpoint",
            message=f"Endpoint '/api/{tool_id}' not found.",
            valid_endpoints=list(TOOL_MAP.keys()),
            brand=BRAND
        ), 404
    if is_maintenance():
        return jsonify(ok=False, error="Service under maintenance", brand=BRAND), 503
    prod = db_one("SELECT * FROM api_products WHERE endpoints LIKE ? AND maintenance = 1", (f"%{tool_id}%",))
    if prod:
        return jsonify(ok=False, error=f"API '{prod['name']}' is under maintenance", brand=BRAND), 503

    user_key = (request.args.get("key") or request.form.get("key") or "").strip()
    if not user_key:
        return _err_response("missing", "🔑 Missing API Key",
            "Pass your key as a query parameter: ?key=YOUR_KEY", f"💎 Get a key from @{TELEGRAM_CONTACT}", 401)

    row, err = check_key(user_key, tool_id)
    if err:
        log_request(user_key, (row or {}).get("name", ""), tool_id,
                    request.query_string.decode()[:300], "DENIED")
        return err

    params = {}
    for p in t["params"]:
        v = (request.args.get(p) or request.form.get(p) or "").strip()
        if not v: return jsonify(ok=False, error=f"Missing parameter '{p}'"), 400
        params[p] = v

    if t["path"] == "__MUSIC__":
        try:
            up = requests.get(f"{MUSIC_API_BASE}/search", params={"song": params["song"]}, timeout=45)
        except requests.Timeout:
            log_request(user_key, row["name"], tool_id, str(params), "TIMEOUT")
            return jsonify(ok=False, error="Music API timeout"), 504
        except Exception as e:
            log_request(user_key, row["name"], tool_id, str(params), "ERROR")
            return jsonify(ok=False, error=f"Music API error: {e}"), 502
        try: data = up.json()
        except Exception: data = {"ok": True, "raw": up.text}
        data["by"] = row.get("by_name") or "SHAYAN_EXPLORER"
        db_write("UPDATE api_keys SET req_count = req_count + 1, last_used = ? WHERE id = ?",
                 (iso(now_utc()), row["id"]))
        log_request(user_key, row["name"], tool_id, str(params), "OK")
        return jsonify(data), up.status_code

    payload = dict(params); payload["key"] = UPSTREAM_KEY
    try:
        up = requests.get(f"{UPSTREAM_BASE}/{t['path']}", params=payload, timeout=45)
        content = up.content
        ctype = up.headers.get("Content-Type", "application/json")
    except requests.Timeout:
        log_request(user_key, row["name"], tool_id, str(params), "TIMEOUT")
        return jsonify(ok=False, error="Upstream timeout"), 504
    except Exception as e:
        log_request(user_key, row["name"], tool_id, str(params), "ERROR")
        return jsonify(ok=False, error=f"Upstream error: {e}"), 502

    if "application/json" in ctype:
        try:
            data = up.json()
            if isinstance(data, dict):
                data.pop("by", None)
                data["by"] = row.get("by_name") or "SHAYAN_EXPLORER"
                db_write("UPDATE api_keys SET req_count = req_count + 1, last_used = ? WHERE id = ?",
                         (iso(now_utc()), row["id"]))
                log_request(user_key, row["name"], tool_id, str(params), "OK")
                return jsonify(data), up.status_code
        except Exception: pass

    db_write("UPDATE api_keys SET req_count = req_count + 1, last_used = ? WHERE id = ?",
             (iso(now_utc()), row["id"]))
    log_request(user_key, row["name"], tool_id, str(params), "OK")
    return Response(content, status=up.status_code, content_type=ctype)

@app.errorhandler(404)
def handle_404(e):
    if request.path.startswith("/api"):
        return jsonify(ok=False, error="Endpoint not found", path=request.path, brand=BRAND), 404
    return e

# ============================================================
#              WEB ROUTES
# ============================================================
@app.route("/")
def root(): return redirect("/admin")

@app.route("/health")
def health():
    return jsonify(ok=True, brand=BRAND, time=iso(now_utc()), db=DB_PATH,
                   telegram=bool(get_bot_token()), contact=TELEGRAM_CONTACT,
                   upstream=UPSTREAM_BASE, tools=len(TOOLS),
                   maintenance=is_maintenance(), bot_running=TG_POLL_RUNNING,
                   qr_logo=bool(get_qr_logo_b64()))

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        wants_json = (request.is_json or "application/json" in (request.headers.get("Accept") or ""))
        data = request.get_json(silent=True) or request.form
        u = (data.get("username") or "").strip()
        p = (data.get("password") or "").strip()
        ok_admin = (u == ADMIN_USER and p == ADMIN_PASS)
        ok_member = False; member_row = None
        if not ok_admin:
            member_row = db_one("SELECT * FROM members WHERE username = ? AND status = 'active'", (u,))
            if member_row and check_password_hash(member_row["password_hash"], p):
                mexp = parse_iso(member_row.get("expires_at"))
                if mexp and now_utc() >= mexp:
                    if wants_json: return jsonify(ok=False, error="Member login expired"), 401
                    return Response(LOGIN_HTML.replace("__ERR__", "Member login expired"), 401, content_type="text/html")
                ok_member = True
        if ok_admin or ok_member:
            session["admin"] = True; session["username"] = u
            if ok_admin:
                session["role"] = "admin"; session["name"] = u
            else:
                session["role"] = "member"; session["name"] = member_row.get("name") or u
                db_write("UPDATE members SET last_login = ? WHERE id = ?", (iso(now_utc()), member_row["id"]))
            if wants_json: return jsonify(ok=True, role=session["role"])
            return redirect("/admin")
        if wants_json: return jsonify(ok=False, error="Invalid username or password"), 401
        return Response(LOGIN_HTML.replace("__ERR__", "Invalid username or password"), 401, content_type="text/html")
    return Response(LOGIN_HTML.replace("__ERR__", ""), content_type="text/html")

@app.route("/admin/logout")
def admin_logout():
    session.clear(); return redirect("/admin/login")

@app.route("/admin")
@admin_required
def admin_home(): return Response(DASH_HTML, content_type="text/html")

# ============================================================
#              ADMIN JSON APIs
# ============================================================
@app.route("/admin/api/me")
@admin_required
def api_me():
    return jsonify(ok=True, username=session.get("username"), role=session.get("role"), name=session.get("name"))

@app.route("/admin/api/tools")
@admin_required
def api_tools(): return jsonify(ok=True, tools=TOOLS)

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
    total_users = db_one("SELECT COUNT(*) c FROM users")["c"]
    total_orders = db_one("SELECT COUNT(*) c FROM orders")["c"]
    total_resellers = db_one("SELECT COUNT(*) c FROM users WHERE reseller_status='approved'")["c"]
    pending_resellers = db_one("SELECT COUNT(*) c FROM users WHERE reseller_status='pending'")["c"]
    total_wallet_deposit = db_one("SELECT COALESCE(SUM(amount),0) s FROM wallet_txns WHERE type='add' AND status='success'")["s"]
    total_revenue_orders = db_one("SELECT COALESCE(SUM(amount),0) s FROM orders")["s"]
    today_orders = db_one("SELECT COUNT(*) c FROM orders WHERE substr(created_at,1,10)=?", (today,))["c"]
    today_revenue = db_one("SELECT COALESCE(SUM(amount),0) s FROM orders WHERE substr(created_at,1,10)=?", (today,))["s"]
    return jsonify(ok=True, total_keys=total_keys, active_keys=active_keys,
                   suspended_keys=suspended, expired_keys=expired,
                   total_requests=total_requests, today_requests=today_requests,
                   total_users=total_users, total_orders=total_orders,
                   total_resellers=total_resellers, pending_resellers=pending_resellers,
                   total_wallet_deposit=total_wallet_deposit,
                   total_revenue=total_revenue_orders,
                   today_orders=today_orders, today_revenue=today_revenue,
                   maintenance=is_maintenance())

@app.route("/admin/api/keys", methods=["GET"])
@admin_required
def api_keys_list():
    q = (request.args.get("q") or "").strip().lower()
    rows = [key_state(r) for r in db_fetch("SELECT * FROM api_keys ORDER BY id DESC")]
    if q:
        rows = [r for r in rows if q in (r["key"] or "").lower()
                or q in (r["name"] or "").lower() or q in (r["tools"] or "").lower()]
    return jsonify(ok=True, keys=rows, total_tools=TOTAL_TOOLS)

@app.route("/admin/api/keys", methods=["POST"])
@admin_required
def api_keys_create():
    d = request.get_json(silent=True) or {}
    key = (d.get("key") or "").strip() or ("FT-" + secrets.token_hex(10).upper())
    if db_one("SELECT id FROM api_keys WHERE key = ?", (key,)):
        return jsonify(ok=False, error="This key exists"), 409
    name = (d.get("name") or "").strip()[:60] or "unnamed"
    by_name = (d.get("by_name") or "").strip()[:60] or "SHAYAN_EXPLORER"
    tools = d.get("tools") or ["all"]
    if isinstance(tools, str): tools = [x.strip() for x in tools.split(",") if x.strip()]
    tools = [t for t in tools if t in TOOL_MAP]
    if not tools or "all" in tools or len(set(tools)) >= TOTAL_TOOLS:
        tools_str = "all"
    else:
        tools_str = ",".join(sorted(set(tools)))
    expires_ms = d.get("expires_ms")
    expires_at = ms_to_iso(expires_ms) if expires_ms else None
    try: req_limit = max(0, int(d.get("req_limit") or 0))
    except: req_limit = 0
    try: price = max(0.0, float(d.get("price") or 0))
    except: price = 0.0
    note = (d.get("note") or "").strip()[:300]
    kid = db_write("INSERT INTO api_keys(key,name,by_name,tools,created_at,expires_at,req_limit,req_count,status,price,note) VALUES (?,?,?,?,?,?,?,0,'active',?,?)",
                   (key, name, by_name, tools_str, iso(now_utc()), expires_at, req_limit, price, note))
    return jsonify(ok=True, key=key_state(db_one("SELECT * FROM api_keys WHERE id = ?", (kid,))))

@app.route("/admin/api/keys/<int:kid>", methods=["PATCH"])
@admin_required
def api_keys_edit(kid):
    if not db_one("SELECT * FROM api_keys WHERE id = ?", (kid,)):
        return jsonify(ok=False, error="Not found"), 404
    d = request.get_json(silent=True) or {}
    updates = {}
    if "name" in d: updates["name"] = (d.get("name") or "").strip()[:60] or "unnamed"
    if "by_name" in d: updates["by_name"] = (d.get("by_name") or "").strip()[:60]
    if "tools" in d:
        tools = d.get("tools") or ["all"]
        if isinstance(tools, str): tools = [x.strip() for x in tools.split(",") if x.strip()]
        tools = [t for t in tools if t in TOOL_MAP]
        if not tools or "all" in tools or len(set(tools)) >= TOTAL_TOOLS:
            updates["tools"] = "all"
        else:
            updates["tools"] = ",".join(sorted(set(tools)))
    if "req_limit" in d:
        try: updates["req_limit"] = max(0, int(d.get("req_limit") or 0))
        except: updates["req_limit"] = 0
    if "expires_ms" in d:
        updates["expires_at"] = ms_to_iso(d.get("expires_ms")) if d.get("expires_ms") else None
    if "price" in d:
        try: updates["price"] = max(0.0, float(d.get("price") or 0))
        except: updates["price"] = 0.0
    if "note" in d: updates["note"] = (d.get("note") or "").strip()[:300]
    if "status" in d and d["status"] in ("active", "suspended"): updates["status"] = d["status"]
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
    try: limit = min(1000, max(1, int(request.args.get("limit") or 200)))
    except: limit = 200
    sql = "SELECT * FROM logs WHERE 1=1"; args = []
    if q:
        sql += " AND (key LIKE ? OR name LIKE ? OR tool LIKE ? OR query LIKE ?)"
        like = f"%{q}%"; args += [like]*4
    sql += " ORDER BY id DESC LIMIT ?"; args.append(limit)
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
    if not name: return jsonify(ok=False, error="Name required"), 400
    pid = db_write("INSERT INTO api_products(name,description,endpoints,price_1d,price_1w,price_1m,price_3m,price_lt,status,maintenance,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                   (name[:80], (d.get("description") or "")[:500],
                    (d.get("endpoints") or "all")[:200],
                    float(d.get("price_1d") or 0), float(d.get("price_1w") or 0),
                    float(d.get("price_1m") or 0), float(d.get("price_3m") or 0),
                    float(d.get("price_lt") or 0), "active", 0, iso(now_utc())))
    return jsonify(ok=True, product=db_one("SELECT * FROM api_products WHERE id=?", (pid,)))

@app.route("/admin/api/products/<int:pid>", methods=["PATCH"])
@admin_required
def api_products_edit(pid):
    d = request.get_json(silent=True) or {}
    updates = {}
    for k in ("name", "description", "endpoints", "status"):
        if k in d: updates[k] = str(d[k])[:500]
    if "maintenance" in d: updates["maintenance"] = 1 if d["maintenance"] else 0
    for k in ("price_1d", "price_1w", "price_1m", "price_3m", "price_lt"):
        if k in d:
            try: updates[k] = float(d[k] or 0)
            except: updates[k] = 0.0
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
    rows = db_fetch("SELECT * FROM users ORDER BY id DESC LIMIT 500")
    for r in rows:
        refresh_user_reseller_status(r)
        r["reseller_active"] = is_active_reseller(r)
    if q:
        rows = [r for r in rows if q in str(r["tg_id"]) or q in (r["username"] or "").lower()
                or q in (r["first_name"] or "").lower()]
    return jsonify(ok=True, users=rows)

@app.route("/admin/api/users/fund", methods=["POST"])
@admin_required
def api_users_fund():
    d = request.get_json(silent=True) or {}
    try: tg_id = int(d.get("tg_id"))
    except: return jsonify(ok=False, error="Invalid tg_id"), 400
    try: amount = float(d.get("amount") or 0)
    except: return jsonify(ok=False, error="Invalid amount"), 400
    action = d.get("action", "add")
    if amount <= 0: return jsonify(ok=False, error="Amount must be > 0"), 400
    u = db_one("SELECT * FROM users WHERE tg_id=?", (tg_id,))
    if not u: return jsonify(ok=False, error="User not found"), 404
    if action == "add":
        new_bal = round(u["wallet"] + amount, 2)
        db_write("UPDATE users SET wallet=? WHERE tg_id=?", (new_bal, tg_id))
        db_write("INSERT INTO wallet_txns(tg_id,amount,type,status,description,created_at) VALUES (?,?,?,?,?,?)",
                 (tg_id, amount, "add", "success", "Admin manual add", iso(now_utc())))
    else:
        new_bal = round(max(0, u["wallet"] - amount), 2)
        db_write("UPDATE users SET wallet=? WHERE tg_id=?", (new_bal, tg_id))
        db_write("INSERT INTO wallet_txns(tg_id,amount,type,status,description,created_at) VALUES (?,?,?,?,?,?)",
                 (tg_id, amount, "deduct", "success", "Admin manual deduct", iso(now_utc())))
    try:
        emoji = "📥" if action == "add" else "📤"
        _tg_send(u["tg_id"], f"{emoji} <b>Wallet Updated by Admin</b>\n\nAmount: <b>₹{amount:.2f}</b>\nBalance: <b>₹{new_bal:.2f}</b>")
    except Exception: pass
    return jsonify(ok=True, wallet=new_bal)

@app.route("/admin/api/orders", methods=["GET"])
@admin_required
def api_orders_list():
    q = (request.args.get("q") or "").strip().lower()
    rows = db_fetch("SELECT o.*, u.username FROM orders o LEFT JOIN users u ON u.tg_id = o.tg_id ORDER BY o.id DESC LIMIT 300")
    if q:
        rows = [r for r in rows if q in (r["product_name"] or "").lower()
                or q in (r["api_key"] or "").lower()
                or q in str(r["tg_id"]) or q in (r["username"] or "").lower()]
    return jsonify(ok=True, orders=rows)

@app.route("/admin/api/resellers", methods=["GET"])
@admin_required
def api_resellers_list():
    rows = db_fetch("SELECT * FROM users WHERE reseller_status='approved' OR reseller_status='pending' ORDER BY id DESC")
    for r in rows:
        refresh_user_reseller_status(r)
        r["reseller_active"] = is_active_reseller(r)
    return jsonify(ok=True, resellers=rows)

@app.route("/admin/api/resellers/<int:tg_id>/remove", methods=["POST"])
@admin_required
def api_reseller_remove(tg_id):
    db_write("UPDATE users SET reseller_status='none', reseller_expires_at=NULL WHERE tg_id=?", (tg_id,))
    try:
        _tg_send(tg_id, "⚠️ <b>Your Reseller Status has been removed by Admin.</b>")
    except Exception: pass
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
    if not text: return jsonify(ok=False, error="Text required"), 400
    users = db_fetch("SELECT tg_id FROM users")
    sent = 0; failed = 0
    for u in users:
        try:
            r = _tg_send(u["tg_id"], text)
            if r and r.get("ok"): sent += 1
            else: failed += 1
        except Exception: failed += 1
        time.sleep(0.05)
    return jsonify(ok=True, sent=sent, failed=failed)

@app.route("/admin/api/telegram/config", methods=["GET"])
@super_admin_required
def api_tg_config():
    return jsonify(ok=True, token=get_bot_token(), chat_id=get_bot_chat(),
                   secret=get_bot_secret(), public_url=get_public_url() or _public_base(),
                   channel_id=get_channel_id(), support_username=get_support_username(),
                   fampay_key_set=bool(get_fampay_key()),
                   maintenance=is_maintenance(),
                   reseller_price=get_setting("reseller_price", "149"),
                   bot_running=TG_POLL_RUNNING)

@app.route("/admin/api/telegram/save-token", methods=["POST"])
@super_admin_required
def api_tg_save_token():
    d = request.get_json(silent=True) or {}
    token = (d.get("token") or "").strip()
    if not token: return jsonify(ok=False, error="Empty"), 400
    try:
        r = requests.get(f"https://api.telegram.org/bot{token}/getMe", timeout=15)
        res = r.json()
        if not res.get("ok"): return jsonify(ok=False, error=res.get("description", "Invalid token")), 400
        bot_username = (res.get("result") or {}).get("username", "")
    except Exception as e:
        return jsonify(ok=False, error=f"Verify failed: {e}"), 500
    set_setting("tg_bot_token", token)
    try: requests.post(f"https://api.telegram.org/bot{token}/deleteWebhook", json={}, timeout=10)
    except Exception: pass
    start_bot_thread()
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
    try: price = float(d.get("price") or 149)
    except: price = 149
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
    if not token: return jsonify(ok=False, error="Save bot token first"), 400
    start_bot_thread()
    test_ok = False
    if get_bot_chat():
        test_ok = bool(_tg_send(get_bot_chat(),
            "✅ <b>Bot is LIVE!</b>\n\n💡 Send /admin to open the admin panel."))
    return jsonify(ok=True, polling=True, test_sent=test_ok, running=TG_POLL_RUNNING)

@app.route("/admin/api/telegram/status", methods=["GET"])
@super_admin_required
def api_tg_status():
    token = get_bot_token()
    if not token: return jsonify(ok=True, configured=False)
    try:
        r = requests.get(f"https://api.telegram.org/bot{token}/getWebhookInfo", timeout=15)
        return jsonify(ok=True, configured=True, info=r.json(), running=TG_POLL_RUNNING)
    except Exception as e:
        return jsonify(ok=False, error=str(e)), 500

@app.route("/admin/api/telegram/test", methods=["POST"])
@super_admin_required
def api_tg_test():
    chat_id = get_bot_chat()
    if not chat_id: return jsonify(ok=False, error="Save Chat ID first"), 400
    res = _tg_send(chat_id, "🧪 <b>Test</b> — Bot connected. Send /admin to open admin panel.")
    if res and res.get("ok"): return jsonify(ok=True)
    return jsonify(ok=False, error=(res or {}).get("description", "Failed")), 400

@app.route("/admin/api/settings/public-url", methods=["POST"])
@super_admin_required
def api_save_public_url():
    d = request.get_json(silent=True) or {}
    set_setting("public_base_url", (d.get("url") or "").strip().rstrip("/"))
    return jsonify(ok=True)

# ============================================================
#       QR CENTER LOGO UPLOAD / REMOVE API
# ============================================================
@app.route("/admin/api/settings/qr-logo", methods=["GET", "POST", "DELETE"])
@super_admin_required
def api_qr_logo():
    if request.method == "GET":
        b64 = get_qr_logo_b64()
        return jsonify(ok=True, has_logo=bool(b64), logo_b64=b64)
    if request.method == "DELETE":
        set_setting("qr_logo_b64", "")
        return jsonify(ok=True)
    # POST upload
    raw_bytes = None
    mime = "image/png"
    if "file" in request.files:
        f = request.files["file"]
        raw_bytes = f.read()
        mime = f.mimetype or "image/png"
    else:
        d = request.get_json(silent=True) or {}
        b64_in = (d.get("logo_b64") or "").strip()
        if b64_in:
            if "," in b64_in:
                hdr, b64_in = b64_in.split(",", 1)
                if ":" in hdr:
                    mime = hdr.split(":")[1].split(";")[0]
            try:
                raw_bytes = base64.b64decode(b64_in)
            except Exception:
                return jsonify(ok=False, error="Invalid base64"), 400
    if not raw_bytes:
        return jsonify(ok=False, error="No image provided"), 400
    if len(raw_bytes) > 1024 * 1024:
        return jsonify(ok=False, error="Logo too large (max 1MB)"), 400
    if not (raw_bytes.startswith(b"\x89PNG") or raw_bytes.startswith(b"\xff\xd8") or raw_bytes.startswith(b"RIFF")):
        return jsonify(ok=False, error="Unsupported image format (use PNG/JPG/WEBP)"), 400
    b64_data = f"data:{mime};base64," + base64.b64encode(raw_bytes).decode()
    set_setting("qr_logo_b64", b64_data)
    return jsonify(ok=True, logo_b64=b64_data)

# ============================================================
#              LOGIN HTML + DASHBOARD HTML
# ============================================================
LOGIN_HTML = r"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>SHAYAN_EXPLORER · Login</title>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;800;900&display=swap" rel="stylesheet">
<style>
body{display:flex;align-items:center;justify-content:center;min-height:100vh;padding:20px;
  font-family:'Inter',sans-serif;color:#e6f0ff;
  background:radial-gradient(1000px 700px at 15% 0%,rgba(0,229,255,.16),transparent 60%),
    radial-gradient(900px 600px at 90% 100%,rgba(139,92,246,.2),transparent 60%),#03060d;margin:0}
.wrap{width:100%;max-width:440px}
.card{background:linear-gradient(160deg,rgba(14,26,45,.94),rgba(5,10,20,.97));
  border:1px solid rgba(0,229,255,.22);border-radius:24px;padding:38px 30px;
  box-shadow:0 40px 100px -40px rgba(0,229,255,.65)}
.logo{width:72px;height:72px;margin:0 auto 18px;border-radius:20px;display:grid;place-items:center;
  font-weight:900;font-size:24px;color:#02121a;background:linear-gradient(135deg,#00e5ff,#8b5cf6);
  box-shadow:0 0 46px rgba(0,229,255,.75)}
h1{font-size:22px;text-align:center;letter-spacing:3px;font-weight:900;
  background:linear-gradient(135deg,#fff,#7fe9ff);-webkit-background-clip:text;color:transparent}
.sub{text-align:center;color:#7b93b5;font-size:10.5px;letter-spacing:3px;margin:8px 0 30px;font-weight:600}
label{display:block;font-size:10px;letter-spacing:2px;color:#7b93b5;margin:16px 0 7px;text-transform:uppercase;font-weight:700}
input{width:100%;padding:14px;border-radius:13px;background:rgba(2,8,16,.85);
  border:1px solid rgba(0,229,255,.2);color:#e6f0ff;font-size:14px;outline:none;font-family:inherit;box-sizing:border-box}
input:focus{border-color:#00e5ff;box-shadow:0 0 0 3px rgba(0,229,255,.15)}
button{width:100%;margin-top:26px;padding:15px;border:0;border-radius:13px;cursor:pointer;
  font-weight:800;letter-spacing:2px;font-size:12.5px;color:#02121a;font-family:inherit;
  background:linear-gradient(135deg,#00e5ff,#3b82f6);box-shadow:0 18px 40px -18px rgba(0,229,255,.9)}
.err{background:rgba(255,77,109,.12);border:1px solid rgba(255,77,109,.4);color:#ffb3c1;
  padding:12px 14px;border-radius:11px;font-size:12.5px;margin-bottom:8px;text-align:center;font-weight:500}
.foot{margin-top:24px;text-align:center;font-size:10px;letter-spacing:2px;color:#7b93b5;font-weight:600}
.foot b{color:#00e5ff;font-weight:800}
</style></head><body>
<div class="wrap"><div class="card">
  <div class="logo">SE</div>
  <h1>SHAYAN_EXPLORER</h1>
  <div class="sub">API MARKETPLACE · ADMIN</div>
  <div class="err" id="errBox" style="display:none">__ERR__</div>
  <form onsubmit="return doLogin(event)" autocomplete="off">
    <label>Username</label><input name="username" id="uName" required autofocus>
    <label>Password</label><input name="password" id="pWord" type="password" required>
    <button type="submit">AUTHENTICATE</button>
  </form>
  <div class="foot">DEVELOPED BY · <b>SHAYAN_EXPLORER</b></div>
</div></div>
<script>
async function doLogin(e){
  e.preventDefault();
  const err = document.getElementById('errBox'); err.style.display = 'none';
  try {
    const r = await fetch('/admin/login', {method:'POST',
      headers:{'Content-Type':'application/json','Accept':'application/json'},
      body: JSON.stringify({username: document.getElementById('uName').value.trim(),
        password: document.getElementById('pWord').value})});
    const d = await r.json();
    if(d.ok){ sessionStorage.setItem('auth','1'); location.href = '/admin'; }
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
:root{--bg:#03060d;--line:rgba(0,229,255,.16);--cyan:#00e5ff;--green:#22e08a;--red:#ff4d6d;--amber:#ffb020;
  --txt:#e6f0ff;--mut:#7b93b5;--r:16px}
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:100%;overflow-x:hidden}
body{font-family:'Inter',system-ui,sans-serif;color:var(--txt);background:var(--bg)}
body::before{content:"";position:fixed;inset:0;pointer-events:none;z-index:0;
  background:radial-gradient(1100px 650px at 10% -10%,rgba(0,229,255,.13),transparent 60%),
    radial-gradient(900px 600px at 100% 0%,rgba(139,92,246,.14),transparent 55%)}
.app{position:relative;z-index:2;display:flex;min-height:100vh;width:100%}
.sidebar{width:240px;flex:0 0 240px;padding:18px 12px;display:flex;flex-direction:column;gap:4px;
  background:linear-gradient(180deg,rgba(8,16,30,.95),rgba(4,9,18,.92));
  border-right:1px solid var(--line);position:sticky;top:0;height:100vh;overflow-y:auto;z-index:60}
.side-head{display:flex;gap:10px;align-items:center;padding:6px 6px 14px;border-bottom:1px solid var(--line);margin-bottom:10px}
.logo{width:40px;height:40px;border-radius:12px;display:grid;place-items:center;font-weight:900;font-size:14px;
  color:#02121a;background:linear-gradient(135deg,#00e5ff,#8b5cf6);box-shadow:0 0 22px rgba(0,229,255,.6)}
.side-title{font-size:12px;font-weight:800;letter-spacing:1.4px}
.side-sub{font-size:8.5px;letter-spacing:1.8px;color:var(--mut);margin-top:2px;font-weight:600}
.nav-item{display:flex;align-items:center;gap:10px;width:100%;padding:10px 12px;border-radius:11px;
  background:transparent;border:1px solid transparent;color:var(--mut);font-size:12px;font-weight:600;
  cursor:pointer;text-align:left;transition:.2s;font-family:inherit;letter-spacing:.3px}
.nav-item span{width:18px;text-align:center;font-size:13px}
.nav-item:hover{background:rgba(0,229,255,.07);color:var(--txt)}
.nav-item.active{background:linear-gradient(90deg,rgba(0,229,255,.18),rgba(0,229,255,.02));
  color:#fff;border-color:rgba(0,229,255,.35)}
.side-foot{margin-top:auto;padding-top:12px;border-top:1px solid var(--line);display:flex;flex-direction:column;gap:10px}
.dev{font-size:9px;letter-spacing:1.5px;color:var(--mut);text-align:center;font-weight:600}
.dev b{color:var(--cyan);font-size:10.5px;letter-spacing:1.2px}
.main{flex:1;min-width:0;width:100%;display:flex;flex-direction:column;overflow-x:hidden}
.topbar{display:flex;align-items:center;gap:10px;padding:12px 16px;position:sticky;top:0;z-index:50;
  background:rgba(4,9,18,.86);backdrop-filter:blur(14px);border-bottom:1px solid var(--line)}
.icon-btn{width:38px;height:38px;border-radius:10px;border:1px solid var(--line);
  background:rgba(0,229,255,.07);color:var(--cyan);font-size:17px;cursor:pointer;display:none;place-items:center;flex:0 0 38px}
.top-brand{font-size:12.5px;font-weight:800;letter-spacing:1.6px}
.top-brand small{display:block;font-size:8.5px;letter-spacing:2px;color:var(--mut);font-weight:600;margin-top:2px}
.top-spacer{flex:1}
.chip{font-size:9.5px;letter-spacing:1.2px;padding:6px 10px;border-radius:999px;
  border:1px solid rgba(34,224,138,.4);color:var(--green);background:rgba(34,224,138,.09);font-weight:700;white-space:nowrap}
.chip.maint{border-color:rgba(255,176,32,.5);color:var(--amber);background:rgba(255,176,32,.12)}
.content{padding:16px;flex:1;width:100%;max-width:100%;overflow-x:hidden}
.view{display:none;animation:fadeIn .4s}
.view.active{display:block}
@keyframes fadeIn{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}
.grid{display:grid;gap:12px}
.g4{grid-template-columns:repeat(4,1fr)}
.card{background:linear-gradient(160deg,rgba(13,24,42,.9),rgba(6,12,24,.88));
  border:1px solid var(--line);border-radius:var(--r);padding:16px;box-shadow:0 20px 44px -28px rgba(0,229,255,.55);min-width:0}
.card h3{margin:0 0 6px;font-size:10px;letter-spacing:1.8px;color:var(--mut);font-weight:700;text-transform:uppercase}
.card .big{font-size:26px;font-weight:900;background:linear-gradient(135deg,#fff,#7fe9ff);
  -webkit-background-clip:text;color:transparent;line-height:1.1}
.card .sub{font-size:10.5px;color:var(--mut);margin-top:6px;font-weight:500}
.panel{background:linear-gradient(160deg,rgba(11,20,36,.92),rgba(5,10,20,.9));
  border:1px solid var(--line);border-radius:var(--r);padding:16px;margin-top:16px;width:100%;max-width:100%}
.panel-head{display:flex;align-items:center;gap:10px;margin-bottom:14px;flex-wrap:wrap}
.panel-head h2{margin:0;font-size:11.5px;letter-spacing:2px;font-weight:800;color:#eaf6ff}
.panel-head .spacer{flex:1}
.btn{padding:9px 14px;border-radius:10px;border:1px solid rgba(0,229,255,.35);
  background:linear-gradient(135deg,rgba(0,229,255,.2),rgba(59,130,246,.16));
  color:#eaffff;font-size:11.5px;font-weight:700;letter-spacing:1px;cursor:pointer;
  transition:.2s;font-family:inherit;white-space:nowrap}
.btn:hover{transform:translateY(-1px);box-shadow:0 14px 30px -14px rgba(0,229,255,.9)}
.btn:disabled{opacity:.5;cursor:not-allowed}
.btn.ghost{background:transparent;border-color:var(--line);color:var(--mut)}
.btn.ghost:hover{color:#fff;border-color:rgba(0,229,255,.5)}
.btn.red{border-color:rgba(255,77,109,.45);background:rgba(255,77,109,.12);color:#ffb3c1}
.btn.green{border-color:rgba(34,224,138,.45);background:rgba(34,224,138,.12);color:#9ff5cd}
.btn.amber{border-color:rgba(255,176,32,.45);background:rgba(255,176,32,.12);color:#ffd894}
.btn.sm{padding:5px 8px;font-size:9.5px;letter-spacing:.6px;border-radius:7px}
.btn.loading{color:transparent;pointer-events:none;position:relative}
.btn.loading::after{content:"";position:absolute;inset:0;margin:auto;width:14px;height:14px;
  border:2px solid rgba(255,255,255,.3);border-top-color:#fff;border-radius:50%;animation:spin .7s linear infinite}
@keyframes spin{to{transform:rotate(360deg)}}
input,select,textarea{width:100%;padding:10px 12px;border-radius:10px;background:rgba(2,8,16,.9);
  border:1px solid rgba(0,229,255,.18);color:var(--txt);font-size:12.5px;outline:none;font-family:inherit}
input:focus,select:focus,textarea:focus{border-color:var(--cyan);box-shadow:0 0 0 3px rgba(0,229,255,.13)}
input[type=file]{padding:8px;font-size:11px}
.search{max-width:220px}
label.fl{display:block;font-size:9.5px;letter-spacing:1.5px;color:var(--mut);margin:12px 0 6px;text-transform:uppercase;font-weight:700}
.tbl-wrap{width:100%;max-width:100%;overflow-x:auto;-webkit-overflow-scrolling:touch;
  border-radius:12px;border:1px solid rgba(0,229,255,.1)}
table{width:100%;border-collapse:collapse;font-size:12px;min-width:720px}
th{text-align:left;padding:10px 8px;font-size:9px;letter-spacing:1.4px;color:var(--mut);
  text-transform:uppercase;background:rgba(0,229,255,.05);border-bottom:1px solid var(--line);
  white-space:nowrap;font-weight:800}
td{padding:10px 8px;border-bottom:1px solid rgba(0,229,255,.07);vertical-align:middle;
  word-break:break-word;overflow-wrap:anywhere;white-space:normal}
tr:hover td{background:rgba(0,229,255,.04)}
.mono{font-family:'JetBrains Mono',monospace;font-size:11px;color:#9de8ff;word-break:break-all;font-weight:500}
.badge{display:inline-block;padding:3px 8px;border-radius:999px;font-size:9px;letter-spacing:.9px;font-weight:800;text-transform:uppercase;white-space:nowrap}
.b-active{background:rgba(34,224,138,.14);color:var(--green);border:1px solid rgba(34,224,138,.35)}
.b-susp{background:rgba(255,176,32,.13);color:var(--amber);border:1px solid rgba(255,176,32,.35)}
.b-exp{background:rgba(255,77,109,.13);color:var(--red);border:1px solid rgba(255,77,109,.35)}
.b-pending{background:rgba(255,176,32,.13);color:var(--amber);border:1px solid rgba(255,176,32,.35)}
.b-maint{background:rgba(139,92,246,.13);color:#c4b5fd;border:1px solid rgba(139,92,246,.4)}
.acts{display:flex;gap:5px;flex-wrap:wrap}
.modal{position:fixed;inset:0;z-index:200;display:none;align-items:center;justify-content:center;
  padding:12px;background:rgba(2,6,14,.88);backdrop-filter:blur(7px)}
.modal.show{display:flex}
.modal-box{width:100%;max-width:620px;max-height:92vh;overflow-y:auto;border-radius:18px;padding:20px;
  background:linear-gradient(160deg,rgba(13,24,42,.98),rgba(5,10,20,.99));
  border:1px solid rgba(0,229,255,.3);box-shadow:0 50px 110px -40px rgba(0,229,255,.85)}
.modal-box h2{margin:0 0 4px;font-size:14.5px;letter-spacing:1.8px}
.modal-box p.hint{margin:0 0 8px;font-size:11px;color:var(--mut)}
.row2{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.toolgrid{display:grid;grid-template-columns:repeat(2,1fr);gap:6px;max-height:210px;
  overflow-y:auto;padding:8px;border-radius:12px;background:rgba(2,8,16,.6);border:1px solid rgba(0,229,255,.12)}
.tool-item{display:flex;align-items:center;gap:6px;padding:6px 7px;border-radius:8px;cursor:pointer;
  font-size:10.5px;color:var(--mut);border:1px solid transparent;min-width:0}
.tool-item span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.tool-item:hover{background:rgba(0,229,255,.07);color:var(--txt);border-color:rgba(0,229,255,.15)}
.tool-item input{width:14px;height:14px;accent-color:#00e5ff;flex:0 0 14px}
.quick{display:flex;gap:6px;flex-wrap:wrap;margin-top:8px}
.empty{padding:26px;text-align:center;color:var(--mut);font-size:12px}
#toasts{position:fixed;top:14px;right:14px;z-index:999;display:flex;flex-direction:column;gap:8px;max-width:320px}
.toast{padding:12px 15px;border-radius:12px;font-size:12px;font-weight:600;
  background:rgba(9,18,32,.97);border:1px solid rgba(0,229,255,.35);color:#dff7ff;
  box-shadow:0 20px 44px -20px rgba(0,229,255,.9);animation:slideIn .3s}
.toast::before{content:"ℹ";font-size:15px;margin-right:6px}
.toast.err{border-color:rgba(255,77,109,.55);color:#ffc2cc}
.toast.err::before{content:"✕"}
.toast.ok{border-color:rgba(34,224,138,.55);color:#a8f7d2}
.toast.ok::before{content:"✓"}
@keyframes slideIn{from{opacity:0;transform:translateX(30px)}to{opacity:1;transform:none}}
.toggle{position:relative;display:inline-block;width:48px;height:25px}
.toggle input{display:none}
.toggle .slider{position:absolute;inset:0;border-radius:25px;background:rgba(255,77,109,.3);
  transition:.3s;cursor:pointer;border:1px solid rgba(255,77,109,.4)}
.toggle .slider:before{content:"";position:absolute;width:19px;height:19px;border-radius:50%;background:#fff;
  top:2px;left:2px;transition:.3s}
.toggle input:checked + .slider{background:rgba(34,224,138,.4);border-color:rgba(34,224,138,.5)}
.toggle input:checked + .slider:before{transform:translateX(23px)}
.doc-item{padding:12px;border-radius:12px;background:rgba(2,8,16,.6);
  border:1px solid rgba(0,229,255,.1);margin-bottom:10px;min-width:0}
.overlay{position:fixed;inset:0;background:rgba(2,6,14,.7);backdrop-filter:blur(2px);
  z-index:55;display:none}
.overlay.show{display:block}
@media(max-width:1024px){
  .g4{grid-template-columns:repeat(2,1fr)}
}
@media(max-width:900px){
  .sidebar{position:fixed;left:0;top:0;height:100vh;transform:translateX(-105%);
    transition:transform .25s ease;box-shadow:0 0 60px rgba(0,229,255,.2)}
  .sidebar.open{transform:translateX(0)}
  .icon-btn{display:grid}
  .content{padding:12px}
  .panel{padding:12px}
  .search{max-width:100%;width:100%}
  .chip{display:none}
}
@media(max-width:600px){
  .g4{grid-template-columns:1fr 1fr}
  .row2{grid-template-columns:1fr}
  .toolgrid{grid-template-columns:1fr}
  .card .big{font-size:22px}
  .top-brand{font-size:11px}
}
</style></head><body>
<div id="toasts"></div>
<div class="app">
  <aside class="sidebar" id="sidebar">
    <div class="side-head">
      <div class="logo">SE</div>
      <div><div class="side-title">SHAYAN_EXPLORER</div><div class="side-sub">API MARKETPLACE</div></div>
    </div>
    <button class="nav-item active" data-view="overview"><span>◈</span> Overview</button>
    <button class="nav-item" data-view="keys"><span>🔑</span> API Keys</button>
    <button class="nav-item" data-view="products"><span>📦</span> Products</button>
    <button class="nav-item" data-view="users"><span>👥</span> Customers</button>
    <button class="nav-item" data-view="orders"><span>🛒</span> Orders</button>
    <button class="nav-item" data-view="resellers"><span>💼</span> Resellers</button>
    <button class="nav-item" data-view="tutorials"><span>🎬</span> Tutorials</button>
    <button class="nav-item" data-view="logs"><span>▤</span> Logs</button>
    <button class="nav-item" data-view="docs"><span>❰❱</span> API Docs</button>
    <button class="nav-item" data-view="settings"><span>⚙️</span> Bot Settings</button>
    <div class="side-foot">
      <div class="dev">DEVELOPED BY<br><b>SHAYAN_EXPLORER</b></div>
      <a class="btn ghost" href="/admin/logout" onclick="sessionStorage.removeItem('auth')" style="text-align:center;text-decoration:none">LOGOUT</a>
    </div>
  </aside>
  <div class="overlay" id="overlay"></div>
  <div class="main">
    <header class="topbar">
      <button class="icon-btn" id="menuBtn">☰</button>
      <div class="top-brand">CONTROL CENTER<small>SHAYAN_EXPLORER · API MARKETPLACE</small></div>
      <div class="top-spacer"></div>
      <div class="chip" id="statusChip">● ONLINE</div>
    </header>
    <div class="content">
      <section class="view active" id="view-overview">
        <div class="grid g4">
          <div class="card"><h3>Total Users</h3><div class="big" id="s-users">—</div><div class="sub" id="s-users-sub">&nbsp;</div></div>
          <div class="card"><h3>Total Orders</h3><div class="big" id="s-orders">—</div><div class="sub" id="s-orders-sub">&nbsp;</div></div>
          <div class="card"><h3>Total Revenue</h3><div class="big" id="s-revenue">—</div><div class="sub" id="s-revenue-sub">&nbsp;</div></div>
          <div class="card"><h3>Wallet Deposits</h3><div class="big" id="s-wallet">—</div><div class="sub">lifetime</div></div>
        </div>
        <div class="grid g4" style="margin-top:12px">
          <div class="card"><h3>Total Keys</h3><div class="big" id="s-keys">—</div><div class="sub" id="s-keys-sub">&nbsp;</div></div>
          <div class="card"><h3>Active Keys</h3><div class="big" id="s-active">—</div><div class="sub">usable now</div></div>
          <div class="card"><h3>Resellers</h3><div class="big" id="s-resellers">—</div><div class="sub" id="s-resellers-sub">&nbsp;</div></div>
          <div class="card"><h3>Today Revenue</h3><div class="big" id="s-today-rev">—</div><div class="sub" id="s-today-orders">&nbsp;</div></div>
        </div>
        <div class="panel">
          <div class="panel-head"><h2>⚡ QUICK ACTIONS</h2><div class="spacer"></div>
            <button class="btn ghost sm" onclick="loadOverview()">REFRESH</button></div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button class="btn" onclick="showView('settings')">⚙️ BOT SETTINGS</button>
            <button class="btn ghost" onclick="showView('products')">📦 PRODUCTS</button>
            <button class="btn ghost" onclick="showView('users')">👥 CUSTOMERS</button>
            <button class="btn ghost" onclick="showView('orders')">🛒 ORDERS</button>
            <button class="btn ghost" onclick="showView('resellers')">💼 RESELLERS</button>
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
          <div class="panel-head"><h2>API PRODUCTS</h2><div class="spacer"></div>
            <button class="btn amber" onclick="applyDefaultPrices(this)">⚡ APPLY ALL PRICES</button>
            <button class="btn" onclick="openProductModal()">+ ADD PRODUCT</button></div>
          <div class="tbl-wrap"><table>
            <thead><tr><th>ID</th><th>Name</th><th>Endpoints</th><th>1D</th><th>1W</th><th>1M</th><th>3M</th><th>LT</th><th>Status</th><th>Maint</th><th>Actions</th></tr></thead>
            <tbody id="productsBody"><tr><td colspan="11" class="empty">Loading…</td></tr></tbody>
          </table></div>
        </div>
      </section>
      <section class="view" id="view-users">
        <div class="panel" style="margin-top:0">
          <div class="panel-head"><h2>CUSTOMERS</h2><div class="spacer"></div>
            <input class="search" id="userSearch" placeholder="Search..." oninput="loadUsers()">
            <button class="btn ghost" onclick="loadUsers()">REFRESH</button></div>
          <div class="tbl-wrap"><table>
            <thead><tr><th>TG ID</th><th>Username</th><th>Name</th><th>Wallet</th><th>Reseller</th><th>Joined</th><th>Actions</th></tr></thead>
            <tbody id="usersBody"><tr><td colspan="7" class="empty">Loading…</td></tr></tbody>
          </table></div>
        </div>
      </section>
      <section class="view" id="view-orders">
        <div class="panel" style="margin-top:0">
          <div class="panel-head"><h2>ORDERS</h2><div class="spacer"></div>
            <input class="search" id="orderSearch" placeholder="Search..." oninput="loadOrders()">
            <button class="btn ghost" onclick="loadOrders()">REFRESH</button></div>
          <div class="tbl-wrap"><table>
            <thead><tr><th>ID</th><th>User</th><th>Product</th><th>Plan</th><th>Amount</th><th>Key</th><th>Expiry</th><th>Date</th></tr></thead>
            <tbody id="ordersBody"><tr><td colspan="8" class="empty">Loading…</td></tr></tbody>
          </table></div>
        </div>
      </section>
      <section class="view" id="view-resellers">
        <div class="panel" style="margin-top:0">
          <div class="panel-head"><h2>RESELLERS (1 MONTH AUTO)</h2><div class="spacer"></div>
            <button class="btn ghost" onclick="loadResellers()">REFRESH</button></div>
          <div class="tbl-wrap"><table>
            <thead><tr><th>TG ID</th><th>Username</th><th>Wallet</th><th>Status</th><th>Expires</th><th>Joined</th><th>Actions</th></tr></thead>
            <tbody id="resellersBody"><tr><td colspan="7" class="empty">Loading…</td></tr></tbody>
          </table></div>
        </div>
      </section>
      <section class="view" id="view-tutorials">
        <div class="panel" style="margin-top:0">
          <div class="panel-head"><h2>TUTORIALS</h2><div class="spacer"></div>
            <button class="btn ghost" onclick="loadTutorials()">REFRESH</button></div>
          <p style="font-size:11px;color:var(--mut);margin-bottom:12px">
            💡 Send a video message to the bot from admin chat to auto-upload.</p>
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
            <button class="btn ghost sm" onclick="copyBaseUrl()">COPY BASE URL</button></div>
          <p style="font-size:11px;color:var(--mut);margin-bottom:12px">
            Base: <span class="mono" id="baseUrl"></span></p>
          <div id="docsList"></div>
        </div>
      </section>
      <section class="view" id="view-settings">
        <div class="panel" style="margin-top:0">
          <div class="panel-head"><h2>⚙️ BOT SETTINGS</h2></div>
          <div style="padding:12px;border-radius:12px;background:rgba(0,229,255,.06);
            border:1px solid rgba(0,229,255,.15);margin-bottom:14px">
            <div style="display:flex;align-items:center;gap:12px">
              <div><b style="color:var(--cyan)">🔧 MAINTENANCE MODE</b><br>
                <span style="font-size:10.5px;color:var(--mut)">Hide menus &amp; block API calls</span></div>
              <div style="flex:1"></div>
              <label class="toggle"><input type="checkbox" id="maintToggle" onchange="toggleMaintenance()"><span class="slider"></span></label>
            </div>
          </div>
          <label class="fl">🤖 BOT TOKEN (from @BotFather)</label>
          <div style="display:flex;gap:8px"><input id="tgToken" placeholder="123456:ABC..." type="password">
            <button class="btn" onclick="saveTgToken(this)">SAVE &amp; VERIFY</button></div>
          <div id="tgTokenStatus" style="font-size:10.5px;color:var(--mut);margin-top:6px">&nbsp;</div>
          <label class="fl">💬 ADMIN CHAT ID</label>
          <div style="display:flex;gap:8px"><input id="tgChat" placeholder="123456789">
            <button class="btn" onclick="saveTgChat(this)">SAVE</button></div>
          <label class="fl">📢 CHANNEL ID</label>
          <div style="display:flex;gap:8px"><input id="tgChannel" placeholder="-100123...">
            <button class="btn" onclick="saveTgChannel(this)">SAVE</button></div>
          <label class="fl">🆘 SUPPORT USERNAME</label>
          <div style="display:flex;gap:8px"><input id="supportUser" placeholder="asgardx5">
            <button class="btn" onclick="saveSupport(this)">SAVE</button></div>
          <label class="fl">💰 RESELLER PRICE (₹ / Month)</label>
          <div style="display:flex;gap:8px"><input id="resellerPrice" type="number" value="149">
            <button class="btn" onclick="saveResellerPrice(this)">SAVE</button></div>
          <label class="fl">🌐 PUBLIC BASE URL</label>
          <div style="display:flex;gap:8px"><input id="publicUrl" placeholder="https://asgard-x5.up.railway.app">
            <button class="btn" onclick="savePublicUrl(this)">SAVE</button></div>

          <hr style="margin:18px 0;border:0;border-top:1px solid var(--line)">
          <h3 style="font-size:11.5px;letter-spacing:2px;margin-bottom:10px;color:var(--cyan)">🖼️ QR CODE CENTER LOGO</h3>
          <div style="display:flex;gap:14px;align-items:center;flex-wrap:wrap;padding:12px;border-radius:12px;background:rgba(0,229,255,.05);border:1px solid rgba(0,229,255,.15)">
            <div id="qrLogoPreviewBox" style="width:84px;height:84px;border-radius:12px;background:rgba(2,8,16,.8);border:1px dashed rgba(0,229,255,.35);display:grid;place-items:center;overflow:hidden;flex:0 0 84px">
              <span style="font-size:10px;color:var(--mut)">NO LOGO</span>
            </div>
            <div style="flex:1;min-width:200px">
              <input type="file" id="qrLogoFile" accept="image/png,image/jpeg,image/webp" style="margin-bottom:8px">
              <div style="display:flex;gap:8px;flex-wrap:wrap">
                <button class="btn green" onclick="uploadQrLogo(this)">UPLOAD LOGO</button>
                <button class="btn red" onclick="removeQrLogo(this)">REMOVE LOGO</button>
              </div>
              <div id="qrLogoStatus" style="font-size:10.5px;color:var(--mut);margin-top:6px">Upload PNG/JPG logo to show in center of payment QR</div>
            </div>
          </div>

          <hr style="margin:18px 0;border:0;border-top:1px solid var(--line)">
          <h3 style="font-size:11.5px;letter-spacing:2px;margin-bottom:10px;color:var(--cyan)">💳 FAMPAY GATEWAY</h3>
          <label class="fl">FAMPAY API KEY</label>
          <div style="display:flex;gap:8px">
            <input id="fpApiKey" placeholder="fam_..." type="text">
            <button class="btn green" onclick="saveFamPay(this)">SAVE FAMPAY</button>
          </div>
          <div style="font-size:10.5px;color:var(--mut);margin-top:8px">
            🔑 Get key from <a href="https://famgateway.in" target="_blank" style="color:var(--cyan)">famgateway.in</a> dashboard.
          </div>
          <hr style="margin:18px 0;border:0;border-top:1px solid var(--line)">
          <h3 style="font-size:11.5px;letter-spacing:2px;margin-bottom:10px;color:var(--cyan)">🚀 BOT CONTROL</h3>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button class="btn green" onclick="installBot(this)">▶ START 24/7 BOT</button>
            <button class="btn ghost" onclick="testBot(this)">🧪 TEST</button>
            <button class="btn ghost" onclick="showTgStatus()">📊 STATUS</button>
          </div>
          <div id="botStatus" style="font-size:10.5px;color:var(--mut);margin-top:8px">&nbsp;</div>
        </div>
      </section>
    </div>
  </div>
</div>

<!-- KEY MODAL -->
<div class="modal" id="keyModal"><div class="modal-box">
  <h2 id="modalTitle">GENERATE KEY</h2>
  <p class="hint">Custom or auto-generated key · choose tools · set expiry</p>
  <label class="fl">API Key</label>
  <div style="display:flex;gap:8px">
    <input id="kKey" placeholder="Leave empty for auto (FT-...)">
    <button class="btn ghost" onclick="randomKey()">🎲</button>
  </div>
  <label class="fl">Key Name</label>
  <input id="kName" placeholder="e.g. Shayan / customer name">
  <label class="fl">Owner / "By" Name</label>
  <input id="kByName" placeholder="e.g. @asgardx5 / SHAYAN_EXPLORER">
  <div class="row2">
    <div><label class="fl">Req Limit (0=unlimited)</label><input id="kLimit" type="number" value="5000"></div>
    <div><label class="fl">Price ₹</label><input id="kPrice" type="number" value="0"></div>
  </div>
  <label class="fl">Expiry</label><input id="kExpiry" type="datetime-local">
  <div class="quick">
    <button class="btn ghost sm" onclick="setExpiry(3600000)">+1h</button>
    <button class="btn ghost sm" onclick="setExpiry(21600000)">+6h</button>
    <button class="btn ghost sm" onclick="setExpiry(86400000)">+1d</button>
    <button class="btn ghost sm" onclick="setExpiry(604800000)">+7d</button>
    <button class="btn ghost sm" onclick="setExpiry(2592000000)">+30d</button>
  </div>
  <label class="fl" style="display:flex;align-items:center;gap:10px">
    <span id="toolsCountLabel">Allowed Tools</span>
    <button class="btn ghost sm" type="button" onclick="toggleAllTools()" id="selAllBtn">SELECT ALL</button>
  </label>
  <div class="toolgrid" id="toolGrid"></div>
  <label class="fl">Note</label><input id="kNote" placeholder="optional note">
  <div style="display:flex;gap:10px;margin-top:18px">
    <button class="btn" style="flex:1" id="saveKeyBtn" onclick="saveKey()">SAVE KEY</button>
    <button class="btn ghost" onclick="closeModal('keyModal')">CANCEL</button>
  </div>
</div></div>

<div class="modal" id="productModal"><div class="modal-box">
  <h2 id="pModalTitle">ADD PRODUCT</h2>
  <label class="fl">Name</label><input id="pName" placeholder="e.g. Instagram Info">
  <label class="fl">Description</label><input id="pDesc" placeholder="Short description">
  <label class="fl">Endpoints (comma tool IDs or "all")</label><input id="pEndpoints" placeholder="insta or insta,email">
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
  <div style="display:flex;gap:10px;margin-top:18px">
    <button class="btn" style="flex:1" id="saveProductBtn" onclick="saveProduct()">SAVE</button>
    <button class="btn ghost" onclick="closeModal('productModal')">CANCEL</button>
  </div>
</div></div>

<div class="modal" id="fundModal"><div class="modal-box">
  <h2 id="fundTitle">ADD FUND</h2>
  <label class="fl">Telegram ID</label><input id="fTgId" type="number">
  <label class="fl">Amount (₹)</label><input id="fAmount" type="number" min="1">
  <label class="fl">Action</label>
  <select id="fAction"><option value="add">➕ Add</option><option value="deduct">➖ Remove</option></select>
  <div style="display:flex;gap:10px;margin-top:18px">
    <button class="btn" style="flex:1" onclick="submitFund(this)">SUBMIT</button>
    <button class="btn ghost" onclick="closeModal('fundModal')">CANCEL</button>
  </div>
</div></div>

<script>
if (!sessionStorage.getItem('auth')) location.replace('/admin/login');
const $ = s => document.querySelector(s);
const $$ = s => Array.from(document.querySelectorAll(s));
const esc = s => String(s==null?'':s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

let TOTAL_TOOLS = 41;

function formatToolsCell(toolsStr){
  if(!toolsStr || toolsStr === 'all') return '<span class="badge b-active">ALL (' + TOTAL_TOOLS + ' APIs)</span>';
  const arr = String(toolsStr).split(',').map(x=>x.trim()).filter(Boolean);
  if(arr.length >= TOTAL_TOOLS) return '<span class="badge b-active">ALL (' + TOTAL_TOOLS + ' APIs)</span>';
  if(arr.length <= 3) return '<span class="badge b-active">' + arr.length + ' APIs</span><div style="font-size:9.5px;color:var(--mut);margin-top:2px">' + esc(arr.join(', ')) + '</div>';
  return '<span class="badge b-active">' + arr.length + ' APIs</span>' +
         '<div style="font-size:9.5px;color:var(--mut);margin-top:2px">' + esc(arr.slice(0,3).join(', ')) + ' +' + (arr.length-3) + ' more</div>';
}

function toast(msg, type='ok'){
  const d = document.createElement('div'); d.className = 'toast ' + type; d.textContent = msg;
  $('#toasts').appendChild(d);
  setTimeout(()=>{ d.style.opacity='0'; d.style.transition='.3s'; }, 2800);
  setTimeout(()=> d.remove(), 3200);
}
async function jget(url){
  const r = await fetch(url, {credentials:'same-origin'});
  if(r.status === 401){ sessionStorage.removeItem('auth'); location.replace('/admin/login'); return null; }
  try { return await r.json(); } catch(e){ return {ok:false}; }
}
async function jsend(url, method, body, btn){
  if(btn){ btn.classList.add('loading'); btn.disabled = true; }
  try {
    const r = await fetch(url, { method, credentials:'same-origin', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body||{}) });
    if(r.status === 401){ sessionStorage.removeItem('auth'); location.replace('/admin/login'); return null; }
    try { return await r.json(); } catch(e){ return {ok:false}; }
  } finally { if(btn){ btn.classList.remove('loading'); btn.disabled = false; } }
}
async function copyText(t){
  try { await navigator.clipboard.writeText(t); toast('Copied ✅'); } catch(e){
    const ta = document.createElement('textarea'); ta.value=t; document.body.appendChild(ta); ta.select();
    document.execCommand('copy'); ta.remove(); toast('Copied ✅');
  }
}

const sidebar = $('#sidebar'), overlay = $('#overlay');
$('#menuBtn').addEventListener('click', ()=>{
  sidebar.classList.toggle('open');
  overlay.classList.toggle('show', sidebar.classList.contains('open'));
});
overlay.addEventListener('click', ()=>{
  sidebar.classList.remove('open');
  overlay.classList.remove('show');
});
$$('.nav-item').forEach(b => b.addEventListener('click', ()=> showView(b.dataset.view)));

function showView(name){
  $$('.view').forEach(v => v.classList.toggle('active', v.id === 'view-'+name));
  $$('.nav-item').forEach(n => n.classList.toggle('active', n.dataset.view === name));
  sidebar.classList.remove('open'); overlay.classList.remove('show');
  const loaders = {overview:loadOverview, keys:loadKeys, products:loadProducts, users:loadUsers,
    orders:loadOrders, resellers:loadResellers, tutorials:loadTutorials, logs:loadLogs,
    docs:renderDocs, settings:loadSettings};
  if(loaders[name]) loaders[name]();
}
function closeModal(id){ $('#'+id).classList.remove('show'); document.body.style.overflow = ''; }

async function loadOverview(){
  const d = await jget('/admin/api/stats');
  if(!d || !d.ok) return;
  $('#s-users').textContent = d.total_users;
  $('#s-users-sub').textContent = d.total_resellers + ' resellers · ' + d.pending_resellers + ' pending';
  $('#s-orders').textContent = d.total_orders;
  $('#s-orders-sub').textContent = d.today_orders + ' today';
  $('#s-revenue').textContent = '₹' + (d.total_revenue||0).toFixed(2);
  $('#s-revenue-sub').textContent = '₹' + (d.today_revenue||0).toFixed(2) + ' today';
  $('#s-wallet').textContent = '₹' + (d.total_wallet_deposit||0).toFixed(2);
  $('#s-keys').textContent = d.total_keys;
  $('#s-keys-sub').textContent = d.suspended_keys + ' susp · ' + d.expired_keys + ' exp';
  $('#s-active').textContent = d.active_keys;
  $('#s-resellers').textContent = d.total_resellers;
  $('#s-resellers-sub').textContent = d.pending_resellers + ' pending';
  $('#s-today-rev').textContent = '₹' + (d.today_revenue||0).toFixed(2);
  $('#s-today-orders').textContent = d.today_orders + ' orders';
  const chip = $('#statusChip');
  if(d.maintenance){ chip.classList.add('maint'); chip.textContent = '● MAINTENANCE'; }
  else { chip.classList.remove('maint'); chip.textContent = '● ONLINE'; }
}

async function loadKeys(){
  const q = $('#keySearch').value.trim();
  const d = await jget('/admin/api/keys?q=' + encodeURIComponent(q));
  if(!d || !d.ok) return;
  if(d.total_tools) TOTAL_TOOLS = d.total_tools;
  const tb = $('#keysBody');
  if(!d.keys.length){ tb.innerHTML = '<tr><td colspan="8" class="empty">No keys yet</td></tr>'; return; }
  tb.innerHTML = d.keys.map(k => {
    let badge = '<span class="badge b-active">ACTIVE</span>';
    if(k.expired) badge = '<span class="badge b-exp">EXPIRED</span>';
    else if(k.status !== 'active') badge = '<span class="badge b-susp">SUSPENDED</span>';
    const exp = k.expires_at ? (new Date(k.expires_at).toLocaleDateString() + ' · ' + esc(k.expires_human)) : 'Never';
    const lim = k.req_limit > 0 ? (k.req_count + ' / ' + k.req_limit) : (k.req_count + ' / ∞');
    return '<tr><td><span class="mono">'+esc(k.key)+'</span></td><td>'+esc(k.name)+'</td>' +
      '<td style="font-size:11px">'+esc(k.by_name||'—')+'</td>' +
      '<td style="min-width:120px">'+formatToolsCell(k.tools)+'</td>' +
      '<td style="font-size:10.5px">'+exp+'</td><td style="white-space:nowrap">'+esc(lim)+'</td>' +
      '<td>'+badge+'</td><td><div class="acts">' +
      '<button class="btn ghost sm" data-act="copy" data-key="'+esc(k.key)+'">COPY</button>' +
      '<button class="btn ghost sm" data-act="edit" data-id="'+k.id+'">EDIT</button>' +
      '<button class="btn amber sm" data-act="reset" data-id="'+k.id+'">RESET</button>' +
      '<button class="btn green sm" data-act="toggle" data-id="'+k.id+'" data-status="'+k.status+'">'+(k.status==='active'?'SUSP':'UNSUSP')+'</button>' +
      '<button class="btn red sm" data-act="del" data-id="'+k.id+'">DEL</button>' +
      '</div></td></tr>';
  }).join('');
}
$('#keysBody').addEventListener('click', async e => {
  const btn = e.target.closest('button[data-act]'); if(!btn) return;
  const act = btn.dataset.act;
  if(act === 'copy'){ copyText(btn.dataset.key); return; }
  if(act === 'edit'){
    const d = await jget('/admin/api/keys');
    const k = d.keys.find(x => String(x.id) === btn.dataset.id);
    if(k) openKeyModal(k); return;
  }
  if(act === 'reset'){
    if(!confirm('Reset counter?')) return;
    const r = await jsend('/admin/api/keys/'+btn.dataset.id+'/reset', 'POST', {}, btn);
    toast(r&&r.ok?'Reset':'Failed', r&&r.ok?'ok':'err'); loadKeys(); return;
  }
  if(act === 'toggle'){
    const ns = btn.dataset.status === 'active' ? 'suspended' : 'active';
    const r = await jsend('/admin/api/keys/'+btn.dataset.id, 'PATCH', {status:ns}, btn);
    toast(r&&r.ok?'Updated':'Failed', r&&r.ok?'ok':'err'); loadKeys(); return;
  }
  if(act === 'del'){
    if(!confirm('Delete key?')) return;
    const r = await jsend('/admin/api/keys/'+btn.dataset.id, 'DELETE', {}, btn);
    toast(r&&r.ok?'Deleted':'Failed', r&&r.ok?'ok':'err'); loadKeys(); return;
  }
});

let EDIT_ID = null;
function setExpiry(ms){
  const d = new Date(Date.now() + ms); const p = n => String(n).padStart(2,'0');
  $('#kExpiry').value = d.getFullYear()+'-'+p(d.getMonth()+1)+'-'+p(d.getDate())+'T'+p(d.getHours())+':'+p(d.getMinutes());
}
function localDateTimeToMs(s){
  if(!s) return NaN;
  const [dp, tp] = s.split('T'); if(!dp||!tp) return NaN;
  const [y,mo,d] = dp.split('-').map(Number);
  const bits = tp.split(':').map(Number);
  return new Date(y, mo-1, d, bits[0]||0, bits[1]||0, 0, 0).getTime();
}
function randomKey(){
  const chars = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'; let out = 'FT-';
  for(let i=0;i<16;i++) out += chars[Math.floor(Math.random()*chars.length)];
  $('#kKey').value = out;
}
function toggleAllTools(){
  const boxes = $$('.toolChk');
  const allChecked = boxes.length && boxes.every(b => b.checked);
  boxes.forEach(b => b.checked = !allChecked);
  updateSelAllBtn();
}
function updateSelAllBtn(){
  const boxes = $$('.toolChk');
  const checkedCount = boxes.filter(b => b.checked).length;
  const allChecked = boxes.length && checkedCount === boxes.length;
  $('#selAllBtn').textContent = allChecked ? 'UNSELECT ALL' : 'SELECT ALL';
  $('#toolsCountLabel').textContent = `Allowed Tools (${checkedCount}/${boxes.length})`;
}
document.addEventListener('change', e => {
  if(e.target.classList && e.target.classList.contains('toolChk')) updateSelAllBtn();
});
async function openKeyModal(k){
  EDIT_ID = k ? k.id : null;
  $('#modalTitle').textContent = k ? 'EDIT KEY' : 'GENERATE KEY';
  $('#kKey').value = k ? k.key : ''; $('#kKey').disabled = !!k;
  $('#kName').value = k ? (k.name||'') : '';
  $('#kByName').value = k ? (k.by_name||'') : '';
  $('#kLimit').value = k ? (k.req_limit||0) : 5000;
  $('#kPrice').value = k ? (k.price||0) : 0;
  $('#kNote').value = k ? (k.note||'') : '';
  if(k && k.expires_ms){ const d = new Date(k.expires_ms); const p=n=>String(n).padStart(2,'0');
    $('#kExpiry').value = d.getFullYear()+'-'+p(d.getMonth()+1)+'-'+p(d.getDate())+'T'+p(d.getHours())+':'+p(d.getMinutes());
  } else setExpiry(86400000);
  const td = await jget('/admin/api/tools');
  const allTools = td.tools || [];
  const sel = k ? (k.tools||'all').split(',') : ['all'];
  const all = sel.includes('all') || sel.length >= allTools.length;
  $('#toolGrid').innerHTML = allTools.map(t =>
    '<label class="tool-item"><input type="checkbox" class="toolChk" value="'+esc(t.id)+'"'+((all||sel.includes(t.id))?' checked':'')+'><span>'+esc((t.emoji||'📦')+' '+t.label)+'</span></label>'
  ).join('');
  updateSelAllBtn();
  $('#keyModal').classList.add('show'); document.body.style.overflow = 'hidden';
}
async function saveKey(){
  const tools = $$('.toolChk').filter(b => b.checked).map(b => b.value);
  if(!tools.length) return toast('Select at least one tool','err');
  const expVal = $('#kExpiry').value;
  const expires_ms = localDateTimeToMs(expVal);
  if(isNaN(expires_ms) || expires_ms <= Date.now()) return toast('Expiry must be future','err');
  const payload = { name: $('#kName').value.trim(), by_name: $('#kByName').value.trim(),
    tools: tools.length >= TOTAL_TOOLS ? ['all'] : tools, expires_ms,
    req_limit: parseInt($('#kLimit').value||'0')||0,
    price: parseFloat($('#kPrice').value||'0')||0, note: $('#kNote').value.trim() };
  const btn = $('#saveKeyBtn');
  let r;
  if(EDIT_ID) r = await jsend('/admin/api/keys/'+EDIT_ID, 'PATCH', payload, btn);
  else { payload.key = $('#kKey').value.trim(); r = await jsend('/admin/api/keys', 'POST', payload, btn); }
  if(r && r.ok){
    toast(EDIT_ID?'Updated':'Generated: ' + r.key.key);
    closeModal('keyModal'); loadKeys();
  } else toast(r && r.error || 'Failed','err');
}

let PEDIT_ID = null;
async function loadProducts(){
  const d = await jget('/admin/api/products');
  if(!d || !d.ok) return;
  const tb = $('#productsBody');
  if(!d.products.length){ tb.innerHTML = '<tr><td colspan="11" class="empty">No products</td></tr>'; return; }
  tb.innerHTML = d.products.map(p => '<tr>' +
    '<td>'+p.id+'</td><td><b>'+esc((p.emoji||'📦')+' '+p.name)+'</b></td>' +
    '<td style="font-size:10px">'+esc(p.endpoints||'all')+'</td>' +
    '<td>₹'+(p.price_1d||0)+'</td><td>₹'+(p.price_1w||0)+'</td><td>₹'+(p.price_1m||0)+'</td>' +
    '<td>₹'+(p.price_3m||0)+'</td><td>₹'+(p.price_lt||0)+'</td>' +
    '<td>'+(p.status==='active'?'<span class="badge b-active">ACTIVE</span>':'<span class="badge b-susp">'+esc(p.status)+'</span>')+'</td>' +
    '<td>'+(p.maintenance?'<span class="badge b-maint">🔧 ON</span>':'<span style="color:#7b93b5">OFF</span>')+'</td>' +
    '<td><div class="acts">' +
      '<button class="btn ghost sm" data-act="edit" data-id="'+p.id+'">EDIT</button>' +
      '<button class="btn amber sm" data-act="maint" data-id="'+p.id+'">'+(p.maintenance?'UNMAINT':'MAINT')+'</button>' +
      '<button class="btn green sm" data-act="toggle" data-id="'+p.id+'">TOGGLE</button>' +
      '<button class="btn red sm" data-act="del" data-id="'+p.id+'">DEL</button>' +
    '</div></td></tr>').join('');
}
async function applyDefaultPrices(btn){
  if(!confirm('Set default prices (1D/1W/1M/3M/LT) for ALL 41 APIs?')) return;
  const r = await jsend('/admin/api/products/apply-default-prices', 'POST', {}, btn);
  if(r && r.ok){ toast('✅ Updated ' + r.updated + ' APIs'); loadProducts(); }
  else toast('Failed','err');
}
$('#productsBody').addEventListener('click', async e => {
  const btn = e.target.closest('button[data-act]'); if(!btn) return;
  const act = btn.dataset.act; const id = btn.dataset.id;
  if(act === 'edit'){
    const d = await jget('/admin/api/products');
    const p = d.products.find(x => String(x.id) === id);
    if(p) openProductModal(p); return;
  }
  if(act === 'maint'){
    const d = await jget('/admin/api/products');
    const p = d.products.find(x => String(x.id) === id);
    if(!p) return;
    const r = await jsend('/admin/api/products/'+id, 'PATCH', {maintenance: p.maintenance ? 0 : 1}, btn);
    toast(r&&r.ok?'Updated':'Failed', r&&r.ok?'ok':'err'); loadProducts(); return;
  }
  if(act === 'toggle'){
    const d = await jget('/admin/api/products');
    const p = d.products.find(x => String(x.id) === id);
    if(!p) return;
    const ns = p.status === 'active' ? 'inactive' : 'active';
    const r = await jsend('/admin/api/products/'+id, 'PATCH', {status:ns}, btn);
    toast(r&&r.ok?'Updated':'Failed', r&&r.ok?'ok':'err'); loadProducts(); return;
  }
  if(act === 'del'){
    if(!confirm('Delete product?')) return;
    const r = await jsend('/admin/api/products/'+id, 'DELETE', {}, btn);
    toast(r&&r.ok?'Deleted':'Failed', r&&r.ok?'ok':'err'); loadProducts(); return;
  }
});
function openProductModal(p){
  PEDIT_ID = p ? p.id : null;
  $('#pModalTitle').textContent = p ? 'EDIT PRODUCT' : 'ADD PRODUCT';
  $('#pName').value = p ? p.name : '';
  $('#pDesc').value = p ? (p.description||'') : '';
  $('#pEndpoints').value = p ? (p.endpoints||'') : '';
  $('#p1d').value = p ? (p.price_1d||0) : 0;
  $('#p1w').value = p ? (p.price_1w||0) : 0;
  $('#p1m').value = p ? (p.price_1m||0) : 0;
  $('#p3m').value = p ? (p.price_3m||0) : 0;
  $('#pLt').value = p ? (p.price_lt||0) : 0;
  $('#pStatus').value = p ? p.status : 'active';
  $('#productModal').classList.add('show'); document.body.style.overflow = 'hidden';
}
async function saveProduct(){
  const payload = {
    name: $('#pName').value.trim(), description: $('#pDesc').value.trim(),
    endpoints: $('#pEndpoints').value.trim() || 'all',
    price_1d: parseFloat($('#p1d').value)||0, price_1w: parseFloat($('#p1w').value)||0,
    price_1m: parseFloat($('#p1m').value)||0, price_3m: parseFloat($('#p3m').value)||0,
    price_lt: parseFloat($('#pLt').value)||0, status: $('#pStatus').value
  };
  if(!payload.name) return toast('Name required','err');
  const btn = $('#saveProductBtn');
  let r;
  if(PEDIT_ID) r = await jsend('/admin/api/products/'+PEDIT_ID, 'PATCH', payload, btn);
  else r = await jsend('/admin/api/products', 'POST', payload, btn);
  if(r && r.ok){ toast('Saved'); closeModal('productModal'); loadProducts(); }
  else toast(r && r.error || 'Failed','err');
}

async function loadUsers(){
  const q = $('#userSearch').value.trim();
  const d = await jget('/admin/api/users?q=' + encodeURIComponent(q));
  if(!d || !d.ok) return;
  const tb = $('#usersBody');
  if(!d.users.length){ tb.innerHTML = '<tr><td colspan="7" class="empty">No users</td></tr>'; return; }
  tb.innerHTML = d.users.map(u => '<tr>' +
    '<td><span class="mono">'+u.tg_id+'</span></td>' +
    '<td>'+(u.username ? '@'+esc(u.username) : '<span style="color:#7b93b5">—</span>')+'</td>' +
    '<td>'+esc(u.first_name||'')+'</td>' +
    '<td><b style="color:var(--green)">₹'+(u.wallet||0).toFixed(2)+'</b></td>' +
    '<td>'+(u.reseller_active ? '<span class="badge b-active">ACTIVE (50%)</span>' :
      (u.reseller_status==='approved' ? '<span class="badge b-exp">EXPIRED</span>' : '<span style="color:#7b93b5">—</span>'))+'</td>' +
    '<td style="font-size:11px">'+(u.created_at||'').slice(0,10)+'</td>' +
    '<td><div class="acts">' +
      '<button class="btn green sm" data-act="addfund" data-id="'+u.tg_id+'">+₹</button>' +
      '<button class="btn amber sm" data-act="deduct" data-id="'+u.tg_id+'">-₹</button>' +
    '</div></td></tr>').join('');
}
$('#usersBody').addEventListener('click', e => {
  const btn = e.target.closest('button[data-act]'); if(!btn) return;
  $('#fTgId').value = btn.dataset.id;
  $('#fAction').value = btn.dataset.act === 'addfund' ? 'add' : 'deduct';
  $('#fAmount').value = '';
  $('#fundModal').classList.add('show'); document.body.style.overflow = 'hidden';
});
async function submitFund(btn){
  const payload = { tg_id: parseInt($('#fTgId').value), amount: parseFloat($('#fAmount').value),
    action: $('#fAction').value };
  if(!payload.tg_id || !payload.amount) return toast('Fill all','err');
  const r = await jsend('/admin/api/users/fund', 'POST', payload, btn);
  if(r && r.ok){ toast('Updated · new balance: ₹'+r.wallet); closeModal('fundModal'); loadUsers(); }
  else toast(r && r.error || 'Failed','err');
}

async function loadOrders(){
  const q = $('#orderSearch').value.trim();
  const d = await jget('/admin/api/orders?q=' + encodeURIComponent(q));
  if(!d || !d.ok) return;
  const tb = $('#ordersBody');
  if(!d.orders.length){ tb.innerHTML = '<tr><td colspan="8" class="empty">No orders</td></tr>'; return; }
  tb.innerHTML = d.orders.map(o => {
    const exp = o.expires_at ? new Date(o.expires_at).toLocaleDateString() : 'Lifetime';
    return '<tr><td>#'+o.id+'</td>' +
      '<td>'+(o.username ? '@'+esc(o.username) : o.tg_id)+'</td>' +
      '<td><b>'+esc(o.product_name)+'</b></td>' +
      '<td>'+esc(o.plan)+'</td>' +
      '<td><b>₹'+(o.amount||0).toFixed(2)+'</b></td>' +
      '<td><span class="mono" style="font-size:10px">'+esc(o.api_key)+'</span> ' +
        '<button class="btn ghost sm" onclick="copyText(\''+esc(o.api_key)+'\')">📋</button></td>' +
      '<td style="font-size:11px">'+exp+'</td>' +
      '<td style="font-size:11px">'+(o.created_at||'').slice(0,16).replace('T',' ')+'</td></tr>';
  }).join('');
}

async function loadResellers(){
  const d = await jget('/admin/api/resellers');
  if(!d || !d.ok) return;
  const tb = $('#resellersBody');
  if(!d.resellers.length){ tb.innerHTML = '<tr><td colspan="7" class="empty">No resellers</td></tr>'; return; }
  tb.innerHTML = d.resellers.map(u => {
    const exp_s = u.reseller_expires_at ? new Date(u.reseller_expires_at).toLocaleDateString() : '—';
    const badge = u.reseller_active ? '<span class="badge b-active">ACTIVE (50% OFF)</span>' : '<span class="badge b-exp">EXPIRED</span>';
    const actions = '<button class="btn red sm" data-act="remove" data-id="'+u.tg_id+'">REMOVE RESELLER</button>';
    return '<tr><td><span class="mono">'+u.tg_id+'</span></td>' +
      '<td>'+(u.username ? '@'+esc(u.username) : 'N/A')+'</td>' +
      '<td><b>₹'+(u.wallet||0).toFixed(2)+'</b></td>' +
      '<td>'+badge+'</td>' +
      '<td style="font-size:11px">'+exp_s+'</td>' +
      '<td style="font-size:11px">'+(u.created_at||'').slice(0,10)+'</td>' +
      '<td>'+actions+'</td></tr>';
  }).join('');
}
$('#resellersBody').addEventListener('click', async e => {
  const btn = e.target.closest('button[data-act]'); if(!btn) return;
  if(btn.dataset.act === 'remove'){
    if(!confirm('Remove this reseller permanently?')) return;
    const r = await jsend('/admin/api/resellers/'+btn.dataset.id+'/remove', 'POST', {}, btn);
    toast(r&&r.ok?'Reseller removed':'Failed', r&&r.ok?'ok':'err'); loadResellers();
  }
});

async function loadTutorials(){
  const d = await jget('/admin/api/tutorials');
  if(!d || !d.ok) return;
  const tb = $('#tutorialsBody');
  if(!d.tutorials.length){ tb.innerHTML = '<div class="empty">No tutorials yet. Send a video via Telegram bot from admin chat.</div>'; return; }
  tb.innerHTML = d.tutorials.map(t => '<div class="card" style="margin-bottom:10px">' +
    '<div style="display:flex;justify-content:space-between;align-items:center">' +
      '<div><b>'+esc(t.title)+'</b><br><span style="font-size:11px;color:var(--mut)">'+(t.created_at||'').slice(0,16).replace('T',' ')+'</span></div>' +
      '<button class="btn red sm" data-act="del" data-id="'+t.id+'">DELETE</button>' +
    '</div></div>').join('');
}
$('#tutorialsBody').addEventListener('click', async e => {
  const btn = e.target.closest('button[data-act]'); if(!btn) return;
  if(btn.dataset.act === 'del'){
    if(!confirm('Delete tutorial?')) return;
    const r = await jsend('/admin/api/tutorials/'+btn.dataset.id, 'DELETE', {}, btn);
    toast(r&&r.ok?'Deleted':'Failed', r&&r.ok?'ok':'err'); loadTutorials();
  }
});

async function loadLogs(){
  const q = $('#logSearch').value.trim();
  const d = await jget('/admin/api/logs?q=' + encodeURIComponent(q));
  if(!d || !d.ok) return;
  const tb = $('#logsBody');
  if(!d.logs.length){ tb.innerHTML = '<tr><td colspan="6" class="empty">No logs</td></tr>'; return; }
  tb.innerHTML = d.logs.map(l => '<tr>' +
    '<td style="font-size:11px">'+(l.ts||'').slice(0,16).replace('T',' ')+'</td>' +
    '<td style="font-size:10px"><span class="mono">'+esc((l.key||'').slice(0,20))+'</span></td>' +
    '<td>'+esc(l.tool)+'</td>' +
    '<td style="font-size:10.5px">'+esc(l.query)+'</td>' +
    '<td style="font-size:10px">'+esc((l.ip||'').slice(0,20))+'</td>' +
    '<td>'+(l.status==='OK'?'<span class="badge b-active">OK</span>':'<span class="badge b-exp">'+esc(l.status)+'</span>')+'</td></tr>').join('');
}

async function renderDocs(){
  $('#baseUrl').textContent = location.origin + '/api';
  const d = await jget('/admin/api/tools');
  if(!d || !d.ok) return;
  const base = location.origin;
  $('#docsList').innerHTML = d.tools.map(t => {
    const params = t.params.map(p => p + '=YOUR_' + p.toUpperCase()).join('&');
    const url = base + '/api/' + t.id + '?key=YOUR_API_KEY&' + params;
    return '<div class="doc-item">' +
      '<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">' +
        '<div style="font-size:12.5px;font-weight:700">'+esc((t.emoji||'📦')+' '+t.label)+'</div>' +
        '<button class="btn ghost sm" onclick="copyText(\''+esc(url)+'\')">📋 COPY URL</button>' +
      '</div>' +
      '<div class="mono" style="margin-top:6px;color:#8ce8ff;font-size:10.5px;word-break:break-all">' +
      esc(url) + '</div></div>';
  }).join('');
}
function copyBaseUrl(){ copyText(location.origin + '/api'); }

async function loadQrLogo(){
  const d = await jget('/admin/api/settings/qr-logo');
  const box = $('#qrLogoPreviewBox');
  if(d && d.ok && d.logo_b64){
    box.innerHTML = '<img src="'+d.logo_b64+'" style="max-width:100%;max-height:100%;object-fit:contain">';
    $('#qrLogoStatus').textContent = '✅ Logo active in center of payment QR';
  } else {
    box.innerHTML = '<span style="font-size:10px;color:var(--mut)">NO LOGO</span>';
    $('#qrLogoStatus').textContent = 'No logo uploaded';
  }
}
async function uploadQrLogo(btn){
  const fileInput = $('#qrLogoFile');
  if(!fileInput.files || !fileInput.files[0]) return toast('Select an image first','err');
  const file = fileInput.files[0];
  if(file.size > 900 * 1024) return toast('Max logo size 900KB','err');
  const fd = new FormData();
  fd.append('file', file);
  if(btn){ btn.classList.add('loading'); btn.disabled = true; }
  try {
    const r = await fetch('/admin/api/settings/qr-logo', {
      method: 'POST', credentials: 'same-origin', body: fd
    });
    const d = await r.json();
    if(d && d.ok){ toast('QR Logo uploaded ✅'); fileInput.value=''; loadQrLogo(); }
    else toast((d && d.error) || 'Upload failed', 'err');
  } catch(e){ toast('Upload error','err'); }
  finally { if(btn){ btn.classList.remove('loading'); btn.disabled = false; } }
}
async function removeQrLogo(btn){
  if(!confirm('Remove QR center logo?')) return;
  const r = await jsend('/admin/api/settings/qr-logo', 'DELETE', {}, btn);
  if(r && r.ok){ toast('QR Logo removed'); $('#qrLogoFile').value=''; loadQrLogo(); }
  else toast('Failed','err');
}

async function loadSettings(){
  const d = await jget('/admin/api/telegram/config');
  if(!d || !d.ok) return;
  $('#tgToken').value = d.token || '';
  $('#tgChat').value = d.chat_id || '';
  $('#tgChannel').value = d.channel_id || '';
  $('#supportUser').value = d.support_username || '';
  $('#resellerPrice').value = d.reseller_price || 149;
  $('#publicUrl').value = d.public_url || location.origin;
  $('#fpApiKey').value = '';
  $('#fpApiKey').placeholder = d.fampay_key_set ? '●●●●● (saved)' : 'fam_...';
  $('#maintToggle').checked = !!d.maintenance;
  $('#botStatus').textContent = d.bot_running ? '✅ Polling active' : '⏸ Not running';
  $('#tgTokenStatus').textContent = d.token ? '✅ Token set (' + d.token.slice(-8) + ')' : 'Not set';
  await loadQrLogo();
}
async function saveTgToken(btn){
  const r = await jsend('/admin/api/telegram/save-token', 'POST', {token: $('#tgToken').value.trim()}, btn);
  if(r && r.ok){ toast('Bot connected: @' + r.bot_username); loadSettings(); }
  else toast(r && r.error || 'Failed','err');
}
async function saveTgChat(btn){
  const r = await jsend('/admin/api/telegram/save-chat', 'POST', {chat_id: $('#tgChat').value.trim()}, btn);
  toast(r&&r.ok?'Saved':'Failed', r&&r.ok?'ok':'err');
}
async function saveTgChannel(btn){
  const r = await jsend('/admin/api/telegram/save-channel', 'POST', {channel_id: $('#tgChannel').value.trim()}, btn);
  toast(r&&r.ok?'Saved':'Failed', r&&r.ok?'ok':'err');
}
async function saveSupport(btn){
  const r = await jsend('/admin/api/telegram/save-support', 'POST', {support_username: $('#supportUser').value.trim()}, btn);
  toast(r&&r.ok?'Saved':'Failed', r&&r.ok?'ok':'err');
}
async function saveResellerPrice(btn){
  const r = await jsend('/admin/api/telegram/save-reseller-price', 'POST', {price: parseFloat($('#resellerPrice').value)||149}, btn);
  toast(r&&r.ok?'Saved':'Failed', r&&r.ok?'ok':'err');
}
async function savePublicUrl(btn){
  const r = await jsend('/admin/api/settings/public-url', 'POST', {url: $('#publicUrl').value.trim()}, btn);
  toast(r&&r.ok?'Saved':'Failed', r&&r.ok?'ok':'err');
}
async function saveFamPay(btn){
  const r = await jsend('/admin/api/telegram/save-fampay', 'POST', {
    api_key: $('#fpApiKey').value.trim()
  }, btn);
  if(r && r.ok){ toast('FamPay key saved'); $('#fpApiKey').value = ''; loadSettings(); }
  else toast(r && r.error || 'Failed','err');
}
async function toggleMaintenance(){
  const enabled = $('#maintToggle').checked;
  const r = await jsend('/admin/api/telegram/maintenance', 'POST', {enabled});
  toast(r&&r.ok ? (enabled?'Maintenance ON':'Maintenance OFF') : 'Failed', r&&r.ok?'ok':'err');
}
async function installBot(btn){
  const r = await jsend('/admin/api/telegram/install', 'POST', {}, btn);
  if(r && r.ok){ toast('Bot started 24/7 ✅'); loadSettings(); }
  else toast(r && r.error || 'Failed','err');
}
async function testBot(btn){
  const r = await jsend('/admin/api/telegram/test', 'POST', {}, btn);
  toast(r&&r.ok?'Test sent ✅':'Failed', r&&r.ok?'ok':'err');
}
async function showTgStatus(){
  const d = await jget('/admin/api/telegram/status');
  if(d && d.ok && d.configured){
    $('#botStatus').textContent = 'Polling: ' + (d.running?'✅ active':'⏸ stopped');
  }
}

loadOverview();
</script>
</body></html>"""

# ============================================================
#              STARTUP
# ============================================================
if __name__ == "__main__":
    if get_bot_token():
        start_bot_thread()
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
