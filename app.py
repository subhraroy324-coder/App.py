# ============================================================
#  SHAYAN_EXPLORER · OSINT API CONTROL CENTER + MARKETPLACE BOT (v7)
#  + Full Telegram API marketplace & reseller system
#  + Razorpay QR payment flow + wallet + orders + admin panel
# ============================================================

import os, sqlite3, secrets, requests, threading, time, re, base64, json
from datetime import datetime, timezone, timedelta
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash
from flask import Flask, request, jsonify, session, redirect, Response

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

# ✅ NO HARDCODED BOT TOKEN — configured via web admin / env vars

app = Flask(__name__)
app.secret_key = SECRET_KEY
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax", JSON_SORT_KEYS=False)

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
TOOL_MAP = {t["id"]: t for t in TOOLS}

# ----------------------------- DB --------------------------------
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
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            key TEXT, name TEXT, tool TEXT, query TEXT,
            ip TEXT, status TEXT, ts TEXT
        );
        CREATE TABLE IF NOT EXISTS members(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL,
            name TEXT DEFAULT '', created_at TEXT NOT NULL,
            status TEXT DEFAULT 'active', created_by TEXT DEFAULT 'telegram',
            last_login TEXT, expires_at TEXT
        );
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);

        -- NEW: marketplace tables
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tg_id INTEGER UNIQUE NOT NULL,
            username TEXT DEFAULT '', first_name TEXT DEFAULT '',
            wallet REAL DEFAULT 0,
            reseller_status TEXT DEFAULT 'none',
            created_at TEXT NOT NULL, last_active TEXT
        );
        CREATE TABLE IF NOT EXISTS wallet_txns(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tg_id INTEGER NOT NULL, amount REAL NOT NULL,
            type TEXT NOT NULL, status TEXT DEFAULT 'pending',
            razorpay_qr_id TEXT DEFAULT '', razorpay_payment_id TEXT DEFAULT '',
            description TEXT DEFAULT '', created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS api_products(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL, description TEXT DEFAULT '',
            endpoints TEXT DEFAULT '',
            price_1d REAL DEFAULT 0, price_1w REAL DEFAULT 0,
            price_1m REAL DEFAULT 0, price_3m REAL DEFAULT 0,
            price_lt REAL DEFAULT 0,
            status TEXT DEFAULT 'active', created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS orders(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tg_id INTEGER NOT NULL, product_id INTEGER NOT NULL,
            product_name TEXT DEFAULT '', plan TEXT NOT NULL,
            amount REAL NOT NULL, api_key TEXT NOT NULL,
            expires_at TEXT, status TEXT DEFAULT 'active',
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS tutorials(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL, file_id TEXT NOT NULL,
            file_type TEXT DEFAULT 'video', created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_logs_key ON logs(key);
        CREATE INDEX IF NOT EXISTS idx_logs_ts  ON logs(ts);
        CREATE INDEX IF NOT EXISTS idx_users_tg ON users(tg_id);
        CREATE INDEX IF NOT EXISTS idx_orders_tg ON orders(tg_id);
        """)
        c.commit()
    finally: c.close()

init_db()

# ----------------------------- TIME ------------------------------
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
        except Exception:
            return None

def ms_to_iso(ms):
    try:
        ms = float(ms)
        return iso(datetime.fromtimestamp(ms / 1000.0, tz=timezone.utc))
    except Exception:
        return None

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

def get_bot_token():
    return get_setting("tg_bot_token") or os.environ.get("TELEGRAM_BOT_TOKEN", "")
def get_bot_chat():    return get_setting("tg_chat_id") or os.environ.get("TELEGRAM_ADMIN_CHAT_ID", "")
def get_bot_secret():  return get_setting("tg_webhook_secret") or os.environ.get("TELEGRAM_WEBHOOK_SECRET", "")
def get_public_url():  return get_setting("public_base_url") or os.environ.get("PUBLIC_BASE_URL", "")
def get_channel_id():  return get_setting("tg_channel_id", "")
def get_support_username(): return get_setting("support_username", TELEGRAM_CONTACT).lstrip("@")
def get_razorpay_id(): return get_setting("razorpay_key_id", "")
def get_razorpay_secret(): return get_setting("razorpay_key_secret", "")
def is_maintenance(): return get_setting("maintenance_mode", "0") == "1"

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
            "The API key you provided does not exist in our database.",
            f"💎 Need a valid key? DM @{TELEGRAM_CONTACT} to buy instantly!", 401)
    if row["status"] != "active":
        return None, _err_response("suspended", "🚫 API Key Suspended",
            "This API key has been suspended by the administrator.",
            f"📩 Contact @{TELEGRAM_CONTACT} to resolve or renew.", 403)
    exp = parse_iso(row["expires_at"])
    if exp and now_utc() >= exp:
        exp_str = exp.strftime("%d %b %Y · %H:%M UTC")
        return None, _err_response("expired", "⛔ API Key Expired",
            f"Your key expired on {exp_str}.",
            f"💎 Buy a fresh key now! DM @{TELEGRAM_CONTACT}", 403)
    allowed = (row["tools"] or "all").split(",")
    if "all" not in allowed and tool_id not in allowed:
        return None, _err_response("forbidden", "🔒 Tool Not Allowed",
            f"Your key is not authorised for the '{tool_id}' endpoint.",
            f"💎 Upgrade your plan · DM @{TELEGRAM_CONTACT}", 403)
    lim = int(row["req_limit"] or 0)
    if lim > 0 and int(row["req_count"] or 0) >= lim:
        return None, _err_response("limit", "📊 Request Limit Reached",
            f"You've used {row['req_count']}/{lim} allowed requests.",
            f"💎 Buy more requests · DM @{TELEGRAM_CONTACT}", 429)
    return row, None

def log_request(key, name, tool, query, status):
    db_write("INSERT INTO logs(key,name,tool,query,ip,status,ts) VALUES (?,?,?,?,?,?,?)",
             (key, name, tool, str(query)[:400],
              request.headers.get("X-Forwarded-For", request.remote_addr or ""),
              status, iso(now_utc())))

# ============================================================
#                    RAZORPAY HELPERS
# ============================================================
def _rp_auth():
    return base64.b64encode(f"{get_razorpay_id()}:{get_razorpay_secret()}".encode()).decode()

def razorpay_create_qr(amount_inr, description=""):
    if not get_razorpay_id() or not get_razorpay_secret():
        return {"error": "Razorpay keys not configured"}
    try:
        r = requests.post(
            "https://api.razorpay.com/v1/qr_codes",
            headers={"Authorization": f"Basic {_rp_auth()}", "Content-Type": "application/json"},
            json={
                "type": "upi_qr",
                "name": BRAND,
                "usage": "single_use",
                "fixed_amount": True,
                "payment_amount": int(round(amount_inr * 100)),
                "description": description or f"Wallet top-up ₹{amount_inr}",
                "close_by": int(time.time()) + 1800,
            }, timeout=20)
        return r.json()
    except Exception as e:
        return {"error": str(e)}

def razorpay_check_qr_payments(qr_id):
    try:
        r = requests.get(
            f"https://api.razorpay.com/v1/qr_codes/{qr_id}/payments",
            headers={"Authorization": f"Basic {_rp_auth()}"}, timeout=15)
        return r.json()
    except Exception as e:
        return {"error": str(e)}

# ============================================================
#          TELEGRAM BOT (24/7 polling + marketplace)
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
    params = {"chat_id": chat_id, "text": text, "parse_mode": parse_mode,
              "disable_web_page_preview": True}
    if reply_markup: params["reply_markup"] = reply_markup
    return _tg_api("sendMessage", **params)

def _tg_photo(chat_id, photo, caption=None, reply_markup=None):
    params = {"chat_id": chat_id, "photo": photo}
    if caption: params["caption"] = caption; params["parse_mode"] = "HTML"
    if reply_markup: params["reply_markup"] = reply_markup
    return _tg_api("sendPhoto", **params)

def _tg_edit(chat_id, message_id, text, reply_markup=None):
    params = {"chat_id": chat_id, "message_id": message_id, "text": text, "parse_mode": "HTML"}
    if reply_markup: params["reply_markup"] = reply_markup
    return _tg_api("editMessageText", **params)

def _tg_delete(chat_id, message_id):
    return _tg_api("deleteMessage", chat_id=chat_id, message_id=message_id)

def _tg_answer_cb(cb_id, text="", show_alert=False):
    return _tg_api("answerCallbackQuery", callback_query_id=cb_id, text=text, show_alert=show_alert)

def _tg_video(chat_id, file_id, caption=None):
    params = {"chat_id": chat_id, "video": file_id}
    if caption: params["caption"] = caption; params["parse_mode"] = "HTML"
    return _tg_api("sendVideo", **params)

def _gen_password(n=12):
    alphabet = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKMNPQRSTUVWXYZ23456789"
    return ''.join(secrets.choice(alphabet) for _ in range(n))

def _public_base():
    return (get_public_url() or "http://localhost:5000").rstrip("/")

def _fmt_duration(td):
    if not td: return "never"
    total = int(td.total_seconds())
    days = total // 86400; hours = (total % 86400) // 3600; mins = (total % 3600) // 60
    parts = []
    if days: parts.append(f"{days}d")
    if hours: parts.append(f"{hours}h")
    if mins and not days: parts.append(f"{mins}m")
    return " ".join(parts) or f"{total}s"

# ---------------------- User helpers ------------------------------
def ensure_user(tg_id, username="", first_name=""):
    row = db_one("SELECT * FROM users WHERE tg_id = ?", (tg_id,))
    if not row:
        db_write("INSERT INTO users(tg_id,username,first_name,wallet,reseller_status,created_at) VALUES (?,?,?,0,'none',?)",
                 (tg_id, username or "", first_name or "", iso(now_utc())))
        row = db_one("SELECT * FROM users WHERE tg_id = ?", (tg_id,))
    else:
        db_write("UPDATE users SET username=?, first_name=?, last_active=? WHERE tg_id=?",
                 (username or row["username"], first_name or row["first_name"],
                  iso(now_utc()), tg_id))
    return row

def notify_channel(tg_id, username, product_name, amount, wallet_balance, api_key):
    ch = get_channel_id().strip()
    if not ch: return
    text = (
        f"🛒 <b>NEW API PURCHASE</b>\n\n"
        f"👤 <b>User:</b> @{username or 'N/A'} (<code>{tg_id}</code>)\n"
        f"📦 <b>API:</b> {product_name}\n"
        f"💰 <b>Amount Paid:</b> ₹{amount}\n"
        f"💳 <b>Wallet Balance:</b> ₹{wallet_balance}\n"
        f"🔑 <b>Key:</b> <code>{api_key}</code>\n"
        f"⏰ <b>Time:</b> {now_utc().strftime('%d %b %Y · %H:%M UTC')}"
    )
    try:
        _tg_send(ch, text)
    except Exception:
        pass

# ---------------------- Keyboards --------------------------------
def main_menu_kb():
    return {"inline_keyboard": [
        [{"text": "🛒 API Shop", "callback_data": "shop"}, {"text": "👤 My Profile", "callback_data": "profile"}],
        [{"text": "📦 My Order", "callback_data": "orders"}, {"text": "💰 My Wallet", "callback_data": "wallet"}],
        [{"text": "💳 Add Fund", "callback_data": "addfund"}, {"text": "📖 How to Purchase", "callback_data": "howto"}],
        [{"text": "🎬 Purchase Tutorial", "callback_data": "tutorial"}, {"text": "🆘 Help & Support", "callback_data": "support"}],
        [{"text": "💼 Become a Reseller", "callback_data": "reseller"}],
    ]}

def back_kb(target="menu"):
    return {"inline_keyboard": [[{"text": "« Back to Menu", "callback_data": target}]]}

def shop_kb():
    products = db_fetch("SELECT * FROM api_products WHERE status='active' ORDER BY id DESC")
    kb = []
    if not products:
        kb.append([{"text": "No APIs available yet", "callback_data": "menu"}])
    else:
        for p in products:
            kb.append([{"text": f"📦 {p['name']}", "callback_data": f"product_{p['id']}"}])
    kb.append([{"text": "« Back to Menu", "callback_data": "menu"}])
    return {"inline_keyboard": kb}

def product_kb(pid):
    p = db_one("SELECT * FROM api_products WHERE id=?", (pid,))
    if not p: return back_kb("shop")
    kb = []
    if p.get("price_1d"): kb.append([{"text": f"📅 1 Day — ₹{p['price_1d']}", "callback_data": f"buy_{pid}_1d"}])
    if p.get("price_1w"): kb.append([{"text": f"📅 1 Week — ₹{p['price_1w']}", "callback_data": f"buy_{pid}_1w"}])
    if p.get("price_1m"): kb.append([{"text": f"📅 1 Month — ₹{p['price_1m']}", "callback_data": f"buy_{pid}_1m"}])
    if p.get("price_3m"): kb.append([{"text": f"📅 3 Months — ₹{p['price_3m']}", "callback_data": f"buy_{pid}_3m"}])
    if p.get("price_lt"): kb.append([{"text": f"♾ Lifetime — ₹{p['price_lt']}", "callback_data": f"buy_{pid}_lt"}])
    kb.append([{"text": "« Back to API Shop", "callback_data": "shop"}])
    return {"inline_keyboard": kb}

# ---------------------- Text constants ---------------------------
WELCOME_TEXT = (
    "🔥 <b>Welcome to SHAYAN_EXPLORER API Store!</b>\n\n"
    "👋 Choose an option below to continue:"
)

HOWTO_TEXT = (
    "📖 <b>HOW TO PURCHASE AN API</b>\n\n"
    "1️⃣ Go to <b>💳 Add Fund</b> and add money to your wallet.\n"
    "2️⃣ Pay via the QR code shown (Razorpay / UPI).\n"
    "3️⃣ Once payment is received, your wallet is credited automatically.\n"
    "4️⃣ Go to <b>🛒 API Shop</b> → choose the API → choose a plan.\n"
    "5️⃣ Confirm the purchase — the system deducts from your wallet.\n"
    "6️⃣ You'll receive the <b>API Key</b>, <b>Base URL</b> and <b>Expiry</b> instantly.\n\n"
    "✅ Every API comes with <b>5000 requests</b>.\n"
    "📞 Need help? Tap <b>🆘 Help & Support</b>."
)

# ---------------------- Helpers ----------------------------------
def _create_member(username, password, duration_str):
    username = (username or "").strip()
    if len(username) < 3 or len(username) > 30 or not all(c.isalnum() or c in "-_." for c in username):
        return False, "❌ Invalid username. Use 3-30 chars: letters/numbers/-/_/."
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
        f"🌐 <b>Login URL:</b>\n<code>{base}/admin/login</code>\n\n"
        "<i>Tap any code block to copy.</i>"
    )
    return True, text

# ---------------------- Buy / Purchase ---------------------------
PLAN_DAYS = {"1d": 1, "1w": 7, "1m": 30, "3m": 90, "lt": 36500}
PLAN_LABEL = {"1d": "1 Day", "1w": "1 Week", "1m": "1 Month", "3m": "3 Months", "lt": "Lifetime"}

def handle_buy(chat_id, message_id, tg_id, pid, plan):
    p = db_one("SELECT * FROM api_products WHERE id=?", (pid,))
    if not p:
        _tg_answer_cb(message_id, "Product not found", True); return
    price_map = {"1d": p["price_1d"], "1w": p["price_1w"], "1m": p["price_1m"],
                 "3m": p["price_3m"], "lt": p["price_lt"]}
    price = float(price_map.get(plan, 0) or 0)
    if price <= 0:
        _tg_answer_cb(message_id, "This plan is not available", True); return

    user = db_one("SELECT * FROM users WHERE tg_id=?", (tg_id,))
    if not user:
        _tg_answer_cb(message_id, "User error", True); return

    is_reseller = (user["reseller_status"] == "approved")
    final_price = price * 0.5 if is_reseller else price
    if user["wallet"] < final_price:
        _tg_answer_cb(message_id, "Insufficient balance", True)
        _tg_edit(chat_id, message_id,
                 f"❌ <b>Insufficient Wallet Balance</b>\n\n"
                 f"💰 Your balance: <b>₹{user['wallet']:.2f}</b>\n"
                 f"🛒 Required: <b>₹{final_price:.2f}</b>\n\n"
                 f"➡️ Please add funds first.",
                 {"inline_keyboard": [[{"text": "💳 Add Fund", "callback_data": "addfund"}],
                                       [{"text": "« Back", "callback_data": "menu"}]]})
        return

    # Deduct wallet
    new_balance = round(user["wallet"] - final_price, 2)
    db_write("UPDATE users SET wallet=? WHERE tg_id=?", (new_balance, tg_id))
    db_write("INSERT INTO wallet_txns(tg_id,amount,type,status,description,created_at) VALUES (?,?,?,?,?,?)",
             (tg_id, final_price, "deduct", "success", f"Purchase: {p['name']} ({PLAN_LABEL[plan]})", iso(now_utc())))

    # Create API key
    key = "FT-" + secrets.token_hex(10).upper()
    days = PLAN_DAYS[plan]
    expires_at = iso(now_utc() + timedelta(days=days)) if plan != "lt" else None
    db_write("INSERT INTO api_keys(key,name,by_name,tools,created_at,expires_at,req_limit,req_count,status,price,note) VALUES (?,?,?,?,?,?,5000,0,'active',?,?)",
             (key, user["username"] or str(tg_id), p["name"],
              p["endpoints"] if p.get("endpoints") else "all",
              iso(now_utc()), expires_at, final_price,
              f"Marketplace order · {p['name']} ({PLAN_LABEL[plan]})"))

    # Create order
    db_write("INSERT INTO orders(tg_id,product_id,product_name,plan,amount,api_key,expires_at,status,created_at) VALUES (?,?,?,?,?,?,?,'active',?)",
             (tg_id, pid, p["name"], plan, final_price, key, expires_at, iso(now_utc())))

    # Notify channel
    notify_channel(tg_id, user.get("username", ""), p["name"], final_price, new_balance, key)

    exp_str = parse_iso(expires_at).strftime("%d %b %Y · %H:%M UTC") if expires_at else "Lifetime"
    base_url = _public_base()
    _tg_edit(chat_id, message_id,
             f"✅ <b>PURCHASE SUCCESSFUL!</b>\n\n"
             f"📦 <b>API:</b> {p['name']}\n"
             f"📅 <b>Plan:</b> {PLAN_LABEL[plan]}\n"
             f"💰 <b>Paid:</b> ₹{final_price:.2f}\n"
             f"💳 <b>New Wallet Balance:</b> ₹{new_balance:.2f}\n\n"
             f"🔑 <b>API Key:</b>\n<code>{key}</code>\n\n"
             f"🌐 <b>Base URL:</b>\n<code>{base_url}/api/</code>\n\n"
             f"⏰ <b>Expires:</b> {exp_str}\n"
             f"📊 <b>Limit:</b> 5000 requests\n\n"
             f"<i>Save this key — it will also appear in 📦 My Order.</i>",
             {"inline_keyboard": [
                 [{"text": "📦 My Orders", "callback_data": "orders"}],
                 [{"text": "🏠 Main Menu", "callback_data": "menu"}]
             ]})

# ---------------------- Add Fund flow ----------------------------
def start_addfund(chat_id, message_id, tg_id):
    if not get_razorpay_id() or not get_razorpay_secret():
        _tg_edit(chat_id, message_id,
                 "⚠️ <b>Payment gateway not configured.</b>\n\n"
                 "Please contact support.",
                 back_kb("menu")); return
    TG_STATE[tg_id] = {"step": "awaiting_fund_amount"}
    _tg_edit(chat_id, message_id,
             "💳 <b>ADD FUND TO WALLET</b>\n\n"
             "Please enter the amount in ₹ (minimum ₹1):\n\n"
             "<i>Example: <code>100</code></i>",
             {"inline_keyboard": [[{"text": "« Cancel", "callback_data": "menu"}]]})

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
    _tg_send(chat_id, f"⏳ Generating QR for ₹{amt:.2f}...")

    qr = razorpay_create_qr(amt, f"Wallet top-up for {tg_id}")
    if not qr or "error" in qr or "image_url" not in qr:
        _tg_send(chat_id, f"❌ Failed to create QR: {qr.get('error', 'unknown error') if isinstance(qr, dict) else qr}")
        return

    qr_id = qr["id"]
    image_url = qr["image_url"]

    db_write("INSERT INTO wallet_txns(tg_id,amount,type,status,razorpay_qr_id,description,created_at) VALUES (?,?,?,?,?,?,?)",
             (tg_id, amt, "add", "pending", qr_id, f"Wallet top-up ₹{amt}", iso(now_utc())))

    msg = _tg_photo(chat_id, image_url,
                    caption=(f"💳 <b>Scan & Pay ₹{amt:.2f}</b>\n\n"
                             f"📱 UPI QR Code — supported by all UPI apps\n"
                             f"⏰ Valid for 30 minutes\n\n"
                             f"<i>Your wallet will be credited automatically once payment is confirmed.</i>"),
                    reply_markup={"inline_keyboard": [[{"text": "❌ Cancel", "callback_data": "menu"}]]})
    if not msg or not msg.get("ok"):
        return
    sent_mid = msg["result"]["message_id"]

    # Start background poller
    t = threading.Thread(target=poll_qr_payment, args=(chat_id, sent_mid, qr_id, amt, tg_id), daemon=True)
    t.start()

def poll_qr_payment(chat_id, message_id, qr_id, amount, tg_id):
    for _ in range(100):  # ~5 minutes
        time.sleep(3)
        res = razorpay_check_qr_payments(qr_id)
        if not res or "error" in res: continue
        items = res.get("items") or []
        if items:
            payment_id = items[0].get("id", "")
            paid_amt = items[0].get("amount", 0) / 100.0
            # Credit wallet
            user = db_one("SELECT * FROM users WHERE tg_id=?", (tg_id,))
            new_bal = round((user["wallet"] if user else 0) + paid_amt, 2)
            db_write("UPDATE users SET wallet=? WHERE tg_id=?", (new_bal, tg_id))
            db_write("UPDATE wallet_txns SET status='success', razorpay_payment_id=? WHERE razorpay_qr_id=?",
                     (payment_id, qr_id))
            _tg_delete(chat_id, message_id)
            _tg_send(chat_id,
                     f"✅ <b>Payment Successful!</b>\n\n"
                     f"💰 <b>Added:</b> ₹{paid_amt:.2f}\n"
                     f"💳 <b>New Balance:</b> ₹{new_bal:.2f}\n"
                     f"🧾 <b>Payment ID:</b> <code>{payment_id}</code>\n\n"
                     f"<i>Thank you! You can now buy APIs from 🛒 API Shop.</i>",
                     {"inline_keyboard": [
                         [{"text": "🛒 API Shop", "callback_data": "shop"}],
                         [{"text": "🏠 Main Menu", "callback_data": "menu"}]
                     ]})
            return
    # Timeout — mark failed & delete QR
    db_write("UPDATE wallet_txns SET status='failed' WHERE razorpay_qr_id=?", (qr_id,))
    try: _tg_delete(chat_id, message_id)
    except Exception: pass
    _tg_send(chat_id, "⏰ QR expired. Tap <b>💳 Add Fund</b> to try again.",
             {"inline_keyboard": [[{"text": "💳 Add Fund", "callback_data": "addfund"}],
                                   [{"text": "🏠 Main Menu", "callback_data": "menu"}]]})

# ---------------------- Menu views -------------------------------
def show_profile(chat_id, message_id, tg_id):
    u = db_one("SELECT * FROM users WHERE tg_id=?", (tg_id,))
    if not u: return
    active = db_one("SELECT COUNT(*) c FROM orders WHERE tg_id=? AND status='active'", (tg_id,))["c"]
    expired = db_one("SELECT COUNT(*) c FROM orders WHERE tg_id=? AND status='expired'", (tg_id,))["c"]
    text = (
        f"👤 <b>MY PROFILE</b>\n\n"
        f"🆔 <b>Telegram ID:</b> <code>{u['tg_id']}</code>\n"
        f"📛 <b>Username:</b> @{u['username'] or 'N/A'}\n"
        f"👋 <b>Name:</b> {u['first_name'] or 'N/A'}\n"
        f"💼 <b>Reseller:</b> {'✅ Approved' if u['reseller_status']=='approved' else ('⏳ Pending' if u['reseller_status']=='pending' else '❌ No')}\n"
        f"💰 <b>Wallet:</b> ₹{u['wallet']:.2f}\n"
        f"🟢 <b>Active Orders:</b> {active}\n"
        f"🔴 <b>Expired Orders:</b> {expired}\n"
        f"📅 <b>Joined:</b> {u['created_at'][:10]}"
    )
    _tg_edit(chat_id, message_id, text, back_kb("menu"))

def show_orders(chat_id, message_id, tg_id):
    orders = db_fetch("SELECT * FROM orders WHERE tg_id=? ORDER BY id DESC LIMIT 20", (tg_id,))
    if not orders:
        _tg_edit(chat_id, message_id,
                 "📦 <b>MY ORDERS</b>\n\nYou haven't purchased any API yet.",
                 {"inline_keyboard": [
                     [{"text": "🛒 API Shop", "callback_data": "shop"}],
                     [{"text": "« Back to Menu", "callback_data": "menu"}]
                 ]}); return
    lines = ["📦 <b>MY ORDERS</b>\n"]
    for o in orders:
        exp = parse_iso(o["expires_at"])
        exp_s = exp.strftime("%d %b %Y") if exp else "Lifetime"
        is_exp = (exp and now_utc() >= exp)
        status = "🔴 EXPIRED" if is_exp else "🟢 ACTIVE"
        lines.append(
            f"\n<b>#{o['id']} · {o['product_name']}</b>\n"
            f"   📅 {PLAN_LABEL.get(o['plan'], o['plan'])} · ₹{o['amount']:.2f}\n"
            f"   {status} · exp {exp_s}\n"
            f"   🔑 <code>{o['api_key']}</code>"
        )
    _tg_edit(chat_id, message_id, "\n".join(lines), back_kb("menu"))

def show_wallet(chat_id, message_id, tg_id):
    u = db_one("SELECT * FROM users WHERE tg_id=?", (tg_id,))
    if not u: return
    total_dep = db_one("SELECT COALESCE(SUM(amount),0) s FROM wallet_txns WHERE tg_id=? AND type='add' AND status='success'", (tg_id,))["s"]
    total_spend = db_one("SELECT COALESCE(SUM(amount),0) s FROM wallet_txns WHERE tg_id=? AND type='deduct' AND status='success'", (tg_id,))["s"]
    success_cnt = db_one("SELECT COUNT(*) c FROM wallet_txns WHERE tg_id=? AND status='success'", (tg_id,))["c"]
    pending_cnt = db_one("SELECT COUNT(*) c FROM wallet_txns WHERE tg_id=? AND status='pending'", (tg_id,))["c"]
    failed_cnt = db_one("SELECT COUNT(*) c FROM wallet_txns WHERE tg_id=? AND status='failed'", (tg_id,))["c"]

    text = (
        f"💰 <b>MY WALLET</b>\n\n"
        f"💳 <b>Current Balance:</b> ₹{u['wallet']:.2f}\n"
        f"📥 <b>Total Deposited:</b> ₹{total_dep:.2f}\n"
        f"📤 <b>Total Spent:</b> ₹{total_spend:.2f}\n\n"
        f"🧾 <b>Transactions:</b>\n"
        f"   ✅ Success: {success_cnt}\n"
        f"   ⏳ Pending: {pending_cnt}\n"
        f"   ❌ Failed: {failed_cnt}"
    )
    _tg_edit(chat_id, message_id, text, {"inline_keyboard": [
        [{"text": "💳 Add Fund", "callback_data": "addfund"},
         {"text": "📜 History", "callback_data": "wallet_history"}],
        [{"text": "« Back to Menu", "callback_data": "menu"}]
    ]})

def show_wallet_history(chat_id, message_id, tg_id):
    txns = db_fetch("SELECT * FROM wallet_txns WHERE tg_id=? ORDER BY id DESC LIMIT 20", (tg_id,))
    if not txns:
        _tg_edit(chat_id, message_id, "📜 <b>WALLET HISTORY</b>\n\nNo transactions yet.",
                 back_kb("wallet")); return
    lines = ["📜 <b>WALLET HISTORY</b>\n"]
    for t in txns:
        emoji = "📥" if t["type"] == "add" else "📤"
        st = {"success": "✅", "pending": "⏳", "failed": "❌"}.get(t["status"], "?")
        amt_s = f"+₹{t['amount']:.2f}" if t["type"] == "add" else f"-₹{t['amount']:.2f}"
        lines.append(f"{emoji} {st} <b>{amt_s}</b> · {t['created_at'][:16].replace('T',' ')}\n   {t['description']}")
    _tg_edit(chat_id, message_id, "\n".join(lines), back_kb("wallet"))

def show_support(chat_id, message_id):
    sup = get_support_username()
    text = (
        f"🆘 <b>HELP & SUPPORT</b>\n\n"
        f"For any assistance, contact our support team:\n\n"
        f"📞 <b>Support:</b> @{sup}\n\n"
        f"<i>Tap the button below to open a chat.</i>"
    )
    _tg_edit(chat_id, message_id, text, {"inline_keyboard": [
        [{"text": "💬 Contact Support", "url": f"https://t.me/{sup}"}],
        [{"text": "« Back to Menu", "callback_data": "menu"}]
    ]})

def show_tutorial(chat_id, message_id):
    rows = db_fetch("SELECT * FROM tutorials ORDER BY id DESC LIMIT 5")
    if not rows:
        _tg_edit(chat_id, message_id,
                 "🎬 <b>PURCHASE TUTORIAL</b>\n\nNo tutorial uploaded yet. Please contact support.",
                 back_kb("menu")); return
    _tg_edit(chat_id, message_id,
             "🎬 <b>PURCHASE TUTORIAL</b>\n\nWatch the video(s) below to learn how to purchase.",
             back_kb("menu"))
    for r in rows[:3]:
        try: _tg_video(chat_id, r["file_id"], caption=f"🎬 <b>{r['title']}</b>")
        except Exception: pass

def show_reseller(chat_id, message_id, tg_id):
    u = db_one("SELECT * FROM users WHERE tg_id=?", (tg_id,))
    if not u: return
    status = u["reseller_status"]
    if status == "approved":
        text = (
            "💼 <b>BECOME A RESELLER</b>\n\n"
            "✅ <b>Your reseller status: APPROVED</b>\n\n"
            "🎉 You get <b>50% OFF</b> on every API purchase!\n"
            "Your discount is applied automatically at checkout."
        )
        kb = {"inline_keyboard": [[{"text": "🛒 API Shop", "callback_data": "shop"}],
                                   [{"text": "« Back to Menu", "callback_data": "menu"}]]}
    elif status == "pending":
        text = ("💼 <b>BECOME A RESELLER</b>\n\n"
                "⏳ <b>Your request is pending admin approval.</b>\n\n"
                "Please wait for confirmation — you'll be notified once approved.")
        kb = back_kb("menu")
    else:
        price = float(get_setting("reseller_price", "149"))
        text = (
            "💼 <b>BECOME A RESELLER</b>\n\n"
            f"💰 <b>Reseller Fee:</b> ₹{price:.0f} (per month)\n\n"
            "✨ <b>Benefits:</b>\n"
            "   • 50% discount on every API\n"
            "   • Resell APIs to your own customers\n"
            "   • Priority support\n"
            "   • Higher limits\n\n"
            "📝 <b>How it works:</b>\n"
            "   1️⃣ Pay the monthly fee (from wallet)\n"
            "   2️⃣ Admin approves your request\n"
            "   3️⃣ You get 50% OFF on all APIs\n\n"
            "💡 The fee is charged from your wallet balance."
        )
        kb = {"inline_keyboard": [
            [{"text": f"💳 Pay ₹{price:.0f} & Apply", "callback_data": "reseller_apply"}],
            [{"text": "« Back to Menu", "callback_data": "menu"}]
        ]}
    _tg_edit(chat_id, message_id, text, kb)

def handle_reseller_apply(chat_id, message_id, tg_id):
    u = db_one("SELECT * FROM users WHERE tg_id=?", (tg_id,))
    if not u: return
    if u["reseller_status"] == "approved":
        _tg_answer_cb(message_id, "Already approved", True); return
    if u["reseller_status"] == "pending":
        _tg_answer_cb(message_id, "Already pending", True); return
    price = float(get_setting("reseller_price", "149"))
    if u["wallet"] < price:
        _tg_answer_cb(message_id, "Insufficient balance", True)
        _tg_edit(chat_id, message_id,
                 f"❌ <b>Insufficient Balance</b>\n\n"
                 f"Required: ₹{price:.0f}\nWallet: ₹{u['wallet']:.2f}",
                 back_kb("reseller")); return
    new_bal = round(u["wallet"] - price, 2)
    db_write("UPDATE users SET wallet=?, reseller_status='pending' WHERE tg_id=?", (new_bal, tg_id))
    db_write("INSERT INTO wallet_txns(tg_id,amount,type,status,description,created_at) VALUES (?,?,?,?,?,?)",
             (tg_id, price, "deduct", "success", f"Reseller monthly fee", iso(now_utc())))
    # Notify admin
    admin_chat = get_bot_chat()
    if admin_chat:
        _tg_send(admin_chat,
                 f"💼 <b>NEW RESELLER REQUEST</b>\n\n"
                 f"👤 @{u['username'] or 'N/A'}\n"
                 f"🆔 <code>{tg_id}</code>\n"
                 f"💰 Paid: ₹{price:.0f}\n\n"
                 f"Approve in admin panel → Resellers.")
    _tg_edit(chat_id, message_id,
             "✅ <b>Application submitted!</b>\n\n"
             "The admin will review your request shortly.",
             back_kb("menu"))

# ---------------------- Update dispatcher ------------------------
def tg_handle_update(update):
    # ---- Callback query ----
    if "callback_query" in update:
        cb = update["callback_query"]
        chat = cb["message"]["chat"]
        chat_id = chat["id"]
        message_id = cb["message"]["message_id"]
        data = cb["data"]
        user = cb["from"]
        tg_id = user["id"]
        ensure_user(tg_id, user.get("username", ""), user.get("first_name", ""))

        if is_maintenance() and session.get("role") != "admin":
            _tg_answer_cb(cb["id"], "🔧 Bot under maintenance", True)
            _tg_edit(chat_id, message_id, "🔧 <b>Bot is under maintenance.</b>\n\nPlease try again later.")
            return

        if data == "menu":
            _tg_answer_cb(cb["id"])
            _tg_edit(chat_id, message_id, WELCOME_TEXT, main_menu_kb())
        elif data == "shop":
            _tg_answer_cb(cb["id"])
            _tg_edit(chat_id, message_id, "🛒 <b>API SHOP</b>\n\nSelect an API to view plans:",
                     shop_kb())
        elif data == "profile":
            _tg_answer_cb(cb["id"])
            show_profile(chat_id, message_id, tg_id)
        elif data == "orders":
            _tg_answer_cb(cb["id"])
            show_orders(chat_id, message_id, tg_id)
        elif data == "wallet":
            _tg_answer_cb(cb["id"])
            show_wallet(chat_id, message_id, tg_id)
        elif data == "wallet_history":
            _tg_answer_cb(cb["id"])
            show_wallet_history(chat_id, message_id, tg_id)
        elif data == "addfund":
            _tg_answer_cb(cb["id"])
            start_addfund(chat_id, message_id, tg_id)
        elif data == "howto":
            _tg_answer_cb(cb["id"])
            _tg_edit(chat_id, message_id, HOWTO_TEXT, back_kb("menu"))
        elif data == "tutorial":
            _tg_answer_cb(cb["id"])
            show_tutorial(chat_id, message_id)
        elif data == "support":
            _tg_answer_cb(cb["id"])
            show_support(chat_id, message_id)
        elif data == "reseller":
            _tg_answer_cb(cb["id"])
            show_reseller(chat_id, message_id, tg_id)
        elif data == "reseller_apply":
            _tg_answer_cb(cb["id"])
            handle_reseller_apply(chat_id, message_id, tg_id)
        elif data.startswith("product_"):
            _tg_answer_cb(cb["id"])
            pid = int(data.split("_")[1])
            p = db_one("SELECT * FROM api_products WHERE id=?", (pid,))
            if not p:
                _tg_edit(chat_id, message_id, "Product not found", back_kb("shop")); return
            desc = p.get("description") or "No description"
            ends = p.get("endpoints") or "all"
            text = (
                f"📦 <b>{p['name']}</b>\n\n"
                f"📝 {desc}\n\n"
                f"🔗 <b>Endpoints:</b> <code>{ends}</code>\n"
                f"📊 <b>Limit:</b> 5000 requests\n\n"
                f"💡 <b>Select a plan:</b>"
            )
            _tg_edit(chat_id, message_id, text, product_kb(pid))
        elif data.startswith("buy_"):
            _tg_answer_cb(cb["id"])
            parts = data.split("_")
            pid = int(parts[1]); plan = parts[2]
            handle_buy(chat_id, message_id, tg_id, pid, plan)
        else:
            _tg_answer_cb(cb["id"])
        return

    # ---- Message ----
    msg = update.get("message") or update.get("edited_message")
    if not msg: return
    chat = msg.get("chat") or {}
    chat_id = chat.get("id")
    text = (msg.get("text") or "").strip()
    user = msg.get("from") or {}
    tg_id = user.get("id")
    if not chat_id or not tg_id: return
    ensure_user(tg_id, user.get("username", ""), user.get("first_name", ""))

    # Admin restriction for admin commands
    low = text.lower()
    if "@" in low: low = low.split("@")[0]

    allowed_chat = get_bot_chat().strip()
    is_admin_chat = (allowed_chat and str(chat_id) == allowed_chat)

    # Admin-only commands
    if low in ("/generate_key", "/generate_key ") or low.startswith("/generate_key "):
        if not is_admin_chat and not (allowed_chat == ""):
            return
        parts = text.split()
        if len(parts) < 4:
            _tg_send(chat_id, "❗ Usage: <code>/generate_key [password] [username] [time]</code>")
            return
        if parts[1] != ADMIN_PASS:
            _tg_send(chat_id, "❌ Wrong admin password."); return
        ok, m = _create_member(parts[2], "", parts[3])
        _tg_send(chat_id, m); return
    if low == "/listmembers" and is_admin_chat:
        rows = db_fetch("SELECT username,status,expires_at FROM members ORDER BY id DESC LIMIT 10")
        if not rows: _tg_send(chat_id, "No members yet."); return
        lines = ["<b>Members:</b>"]
        for r in rows:
            exp = parse_iso(r["expires_at"]); exp_s = exp.strftime("%d %b %Y") if exp else "never"
            lines.append(f"• <code>{r['username']}</code> · {r['status']} · exp {exp_s}")
        _tg_send(chat_id, "\n".join(lines)); return
    if low == "/cancel":
        TG_STATE.pop(tg_id, None); _tg_send(chat_id, "❌ Cancelled."); return

    # /start — fire emoji auto-delete then menu
    if low in ("/start", "/menu", "/help"):
        if is_maintenance() and not is_admin_chat:
            _tg_send(chat_id, "🔧 <b>Bot is under maintenance.</b>\n\nPlease try again later.")
            return
        fire = _tg_send(chat_id, "🔥")
        time.sleep(1.2)
        if fire and fire.get("ok"):
            try: _tg_delete(chat_id, fire["result"]["message_id"])
            except Exception: pass
        _tg_send(chat_id, WELCOME_TEXT, main_menu_kb())
        return

    # Admin upload tutorial video
    if is_admin_chat and msg.get("video"):
        file_id = msg["video"]["file_id"]
        caption = msg.get("caption") or "Purchase Tutorial"
        db_write("INSERT INTO tutorials(title,file_id,file_type,created_at) VALUES (?,?,?,?)",
                 (caption[:80], file_id, "video", iso(now_utc())))
        _tg_send(chat_id, "✅ <b>Tutorial video saved!</b>")
        return

    # Handle Add Fund amount input
    state = TG_STATE.get(tg_id)
    if state and state.get("step") == "awaiting_fund_amount":
        handle_fund_amount(chat_id, tg_id, text)
        return

    # Default — show menu
    if is_maintenance() and not is_admin_chat:
        _tg_send(chat_id, "🔧 <b>Bot is under maintenance.</b>")
        return
    _tg_send(chat_id, WELCOME_TEXT, main_menu_kb())

# ---------------------- Webhook + Poller -------------------------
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
        print("[bot] No token — poller NOT started. Configure in admin panel.")
        return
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
                print(f"[bot] getUpdates err: {data.get('description')}")
                time.sleep(5); continue
            for upd in data.get("result", []):
                TG_OFFSET = max(TG_OFFSET, upd.get("update_id", 0) + 1)
                try: tg_handle_update(upd)
                except Exception as e: print(f"[bot] handle err: {e}")
        except requests.Timeout:
            continue
        except Exception as e:
            print(f"[bot] loop err: {e}")
            time.sleep(5)

def start_bot_thread():
    if TG_POLL_RUNNING: return
    t = threading.Thread(target=_bot_poller, daemon=True, name="tg-poller")
    t.start()

# ----------------------------- PROXY API -------------------------
@app.route("/api/<tool_id>", methods=["GET"])
def proxy(tool_id):
    t = TOOL_MAP.get(tool_id)
    if not t: return jsonify(ok=False, error="Unknown endpoint"), 404
    if is_maintenance():
        return jsonify(ok=False, error="Service under maintenance"), 503
    user_key = (request.args.get("key") or "").strip()
    if not user_key:
        return _err_response("missing", "🔑 Missing API Key",
            "You must pass your key as a query parameter.",
            f"💎 Get a key from @{TELEGRAM_CONTACT}", 401)

    row, err = check_key(user_key, tool_id)
    if err:
        log_request(user_key, (row or {}).get("name", ""), tool_id,
                    request.query_string.decode()[:300], "DENIED")
        return err

    params = {}
    for p in t["params"]:
        v = (request.args.get(p) or "").strip()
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

# ----------------------------- ROUTES ----------------------------
@app.route("/")
def root(): return redirect("/admin")

@app.route("/health")
def health():
    return jsonify(ok=True, brand=BRAND, time=iso(now_utc()), db=DB_PATH,
                   telegram=bool(get_bot_token()), contact=TELEGRAM_CONTACT,
                   upstream=UPSTREAM_BASE, tools=len(TOOLS),
                   maintenance=is_maintenance(), bot_running=TG_POLL_RUNNING)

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
                    return Response(LOGIN_HTML.replace("__ERR__", "Member login expired"),
                                    401, content_type="text/html")
                ok_member = True
        if ok_admin or ok_member:
            session["admin"] = True; session["username"] = u
            if ok_admin:
                session["role"] = "admin"; session["name"] = u
            else:
                session["role"] = "member"; session["name"] = member_row.get("name") or u
                db_write("UPDATE members SET last_login = ? WHERE id = ?",
                         (iso(now_utc()), member_row["id"]))
            if wants_json: return jsonify(ok=True, role=session["role"])
            return redirect("/admin")
        if wants_json: return jsonify(ok=False, error="Invalid username or password"), 401
        return Response(LOGIN_HTML.replace("__ERR__", "Invalid username or password"),
                        401, content_type="text/html")
    return Response(LOGIN_HTML.replace("__ERR__", ""), content_type="text/html")

@app.route("/admin/logout")
def admin_logout():
    session.clear(); return redirect("/admin/login")

@app.route("/admin")
@admin_required
def admin_home(): return Response(DASH_HTML, content_type="text/html")

# ----------------------------- ADMIN API -------------------------
@app.route("/admin/api/me")
@admin_required
def api_me():
    return jsonify(ok=True, username=session.get("username"),
                   role=session.get("role"), name=session.get("name"))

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
    return jsonify(ok=True, keys=rows, server_now=iso(now_utc()))

@app.route("/admin/api/keys", methods=["POST"])
@admin_required
def api_keys_create():
    d = request.get_json(silent=True) or {}
    key = (d.get("key") or "").strip() or ("FT-" + secrets.token_hex(10).upper())
    if db_one("SELECT id FROM api_keys WHERE key = ?", (key,)):
        return jsonify(ok=False, error="This key exists"), 409
    name = (d.get("name") or "").strip()[:60] or "unnamed"
    by_name = (d.get("by_name") or "").strip()[:60]
    tools = d.get("tools") or ["all"]
    if isinstance(tools, str): tools = [x.strip() for x in tools.split(",") if x.strip()]
    tools = [t for t in tools if t in TOOL_MAP]
    tools_str = "all" if (not tools or "all" in tools) else ",".join(sorted(set(tools)))
    expires_ms = d.get("expires_ms")
    expires_at = ms_to_iso(expires_ms) if expires_ms else None
    try: req_limit = max(0, int(d.get("req_limit") or 0))
    except Exception: req_limit = 0
    try: price = max(0.0, float(d.get("price") or 0))
    except Exception: price = 0.0
    note = (d.get("note") or "").strip()[:300]
    kid = db_write("INSERT INTO api_keys(key,name,by_name,tools,created_at,expires_at,req_limit,req_count,status,price,note) VALUES (?,?,?,?,?,?,?,0,'active',?,?)",
                   (key, name, by_name, tools_str, iso(now_utc()), expires_at, req_limit, price, note))
    row = key_state(db_one("SELECT * FROM api_keys WHERE id = ?", (kid,)))
    return jsonify(ok=True, key=row)

@app.route("/admin/api/keys/<int:kid>", methods=["PATCH"])
@admin_required
def api_keys_edit(kid):
    row = db_one("SELECT * FROM api_keys WHERE id = ?", (kid,))
    if not row: return jsonify(ok=False, error="Not found"), 404
    d = request.get_json(silent=True) or {}
    updates = {}
    if "name" in d: updates["name"] = (d.get("name") or "").strip()[:60] or "unnamed"
    if "by_name" in d: updates["by_name"] = (d.get("by_name") or "").strip()[:60]
    if "tools" in d:
        tools = d.get("tools") or ["all"]
        if isinstance(tools, str): tools = [x.strip() for x in tools.split(",") if x.strip()]
        tools = [t for t in tools if t in TOOL_MAP]
        updates["tools"] = "all" if (not tools or "all" in tools) else ",".join(sorted(set(tools)))
    if "req_limit" in d:
        try: updates["req_limit"] = max(0, int(d.get("req_limit") or 0))
        except Exception: updates["req_limit"] = 0
    if "expires_ms" in d:
        updates["expires_at"] = ms_to_iso(d.get("expires_ms")) if d.get("expires_ms") else None
    if "price" in d:
        try: updates["price"] = max(0.0, float(d.get("price") or 0))
        except Exception: updates["price"] = 0.0
    if "note" in d: updates["note"] = (d.get("note") or "").strip()[:300]
    if "status" in d and d["status"] in ("active", "suspended"): updates["status"] = d["status"]
    if updates:
        sets = ", ".join(f"{k}=?" for k in updates)
        db_write(f"UPDATE api_keys SET {sets} WHERE id=?", tuple(updates.values()) + (kid,))
    return jsonify(ok=True, key=key_state(db_one("SELECT * FROM api_keys WHERE id = ?", (kid,))))

@app.route("/admin/api/keys/<int:kid>/reset", methods=["POST"])
@admin_required
def api_keys_reset(kid):
    if not db_one("SELECT id FROM api_keys WHERE id=?", (kid,)):
        return jsonify(ok=False, error="Not found"), 404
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
    key = (request.args.get("key") or "").strip()
    try: limit = min(1000, max(1, int(request.args.get("limit") or 200)))
    except Exception: limit = 200
    sql = "SELECT * FROM logs WHERE 1=1"; args = []
    if key: sql += " AND key = ?"; args.append(key)
    if q:
        sql += " AND (key LIKE ? OR name LIKE ? OR tool LIKE ? OR query LIKE ?)"
        like = f"%{q}%"; args += [like, like, like, like]
    sql += " ORDER BY id DESC LIMIT ?"; args.append(limit)
    return jsonify(ok=True, logs=db_fetch(sql, tuple(args)))

# ---- Products ----
@app.route("/admin/api/products", methods=["GET"])
@admin_required
def api_products_list():
    return jsonify(ok=True, products=db_fetch("SELECT * FROM api_products ORDER BY id DESC"))

@app.route("/admin/api/products", methods=["POST"])
@admin_required
def api_products_create():
    d = request.get_json(silent=True) or {}
    name = (d.get("name") or "").strip()
    if not name: return jsonify(ok=False, error="Name required"), 400
    pid = db_write("INSERT INTO api_products(name,description,endpoints,price_1d,price_1w,price_1m,price_3m,price_lt,status,created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                   (name[:80], (d.get("description") or "")[:500],
                    (d.get("endpoints") or "all")[:200],
                    float(d.get("price_1d") or 0), float(d.get("price_1w") or 0),
                    float(d.get("price_1m") or 0), float(d.get("price_3m") or 0),
                    float(d.get("price_lt") or 0), "active", iso(now_utc())))
    return jsonify(ok=True, product=db_one("SELECT * FROM api_products WHERE id=?", (pid,)))

@app.route("/admin/api/products/<int:pid>", methods=["PATCH"])
@admin_required
def api_products_edit(pid):
    d = request.get_json(silent=True) or {}
    updates = {}
    for k in ("name", "description", "endpoints", "status"):
        if k in d: updates[k] = str(d[k])[:500]
    for k in ("price_1d", "price_1w", "price_1m", "price_3m", "price_lt"):
        if k in d:
            try: updates[k] = float(d[k] or 0)
            except Exception: updates[k] = 0.0
    if updates:
        sets = ", ".join(f"{k}=?" for k in updates)
        db_write(f"UPDATE api_products SET {sets} WHERE id=?", tuple(updates.values()) + (pid,))
    return jsonify(ok=True, product=db_one("SELECT * FROM api_products WHERE id=?", (pid,)))

@app.route("/admin/api/products/<int:pid>", methods=["DELETE"])
@admin_required
def api_products_delete(pid):
    db_write("DELETE FROM api_products WHERE id=?", (pid,))
    return jsonify(ok=True)

# ---- Users / Customers ----
@app.route("/admin/api/users", methods=["GET"])
@admin_required
def api_users_list():
    q = (request.args.get("q") or "").strip().lower()
    rows = db_fetch("SELECT * FROM users ORDER BY id DESC LIMIT 500")
    if q:
        rows = [r for r in rows if q in str(r["tg_id"]) or q in (r["username"] or "").lower()
                or q in (r["first_name"] or "").lower()]
    return jsonify(ok=True, users=rows)

@app.route("/admin/api/users/fund", methods=["POST"])
@admin_required
def api_users_fund():
    d = request.get_json(silent=True) or {}
    try: tg_id = int(d.get("tg_id"))
    except Exception: return jsonify(ok=False, error="Invalid tg_id"), 400
    try: amount = float(d.get("amount") or 0)
    except Exception: return jsonify(ok=False, error="Invalid amount"), 400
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
    # Notify user
    if u["tg_id"]:
        try:
            emoji = "📥" if action == "add" else "📤"
            _tg_send(u["tg_id"],
                     f"{emoji} <b>Wallet Updated by Admin</b>\n\n"
                     f"Amount: <b>₹{amount:.2f}</b>\n"
                     f"New Balance: <b>₹{new_bal:.2f}</b>")
        except Exception: pass
    return jsonify(ok=True, wallet=new_bal)

# ---- Orders ----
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

# ---- Resellers ----
@app.route("/admin/api/resellers", methods=["GET"])
@admin_required
def api_resellers_list():
    rows = db_fetch("SELECT * FROM users WHERE reseller_status IN ('pending','approved','rejected') ORDER BY id DESC")
    return jsonify(ok=True, resellers=rows)

@app.route("/admin/api/resellers/<int:tg_id>/approve", methods=["POST"])
@admin_required
def api_reseller_approve(tg_id):
    u = db_one("SELECT * FROM users WHERE tg_id=?", (tg_id,))
    if not u: return jsonify(ok=False, error="User not found"), 404
    db_write("UPDATE users SET reseller_status='approved' WHERE tg_id=?", (tg_id,))
    try:
        _tg_send(tg_id,
                 "🎉 <b>RESELLER APPROVED!</b>\n\n"
                 "✅ You are now an official reseller.\n"
                 "💰 You get <b>50% OFF</b> on every API purchase!\n\n"
                 "The discount is applied automatically.",
                 {"inline_keyboard": [[{"text": "🛒 API Shop", "callback_data": "shop"}]]})
    except Exception: pass
    return jsonify(ok=True)

@app.route("/admin/api/resellers/<int:tg_id>/reject", methods=["POST"])
@admin_required
def api_reseller_reject(tg_id):
    db_write("UPDATE users SET reseller_status='rejected' WHERE tg_id=?", (tg_id,))
    try:
        _tg_send(tg_id, "❌ <b>Reseller request rejected.</b>\n\nContact support for more info.")
    except Exception: pass
    return jsonify(ok=True)

# ---- Tutorials ----
@app.route("/admin/api/tutorials", methods=["GET"])
@admin_required
def api_tutorials_list():
    return jsonify(ok=True, tutorials=db_fetch("SELECT * FROM tutorials ORDER BY id DESC"))

@app.route("/admin/api/tutorials/<int:tid>", methods=["DELETE"])
@admin_required
def api_tutorial_delete(tid):
    db_write("DELETE FROM tutorials WHERE id=?", (tid,))
    return jsonify(ok=True)

# ---- Broadcast ----
@app.route("/admin/api/broadcast", methods=["POST"])
@admin_required
def api_broadcast():
    d = request.get_json(silent=True) or {}
    text = (d.get("text") or "").strip()
    if not text: return jsonify(ok=False, error="Text required"), 400
    users = db_fetch("SELECT tg_id FROM users WHERE tg_id IS NOT NULL")
    sent = 0; failed = 0
    for u in users:
        try:
            r = _tg_send(u["tg_id"], text)
            if r and r.get("ok"): sent += 1
            else: failed += 1
        except Exception: failed += 1
        time.sleep(0.05)
    return jsonify(ok=True, sent=sent, failed=failed)

# ---- Bot config ----
@app.route("/admin/api/telegram/config", methods=["GET"])
@super_admin_required
def api_tg_config():
    return jsonify(ok=True, token=get_bot_token(), chat_id=get_bot_chat(),
                   secret=get_bot_secret(), public_url=get_public_url(),
                   channel_id=get_channel_id(), support_username=get_support_username(),
                   razorpay_key_id=get_razorpay_id(),
                   razorpay_key_secret_set=bool(get_razorpay_secret()),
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
        if not res.get("ok"):
            return jsonify(ok=False, error=res.get("description", "Invalid token")), 400
        bot_username = (res.get("result") or {}).get("username", "")
    except Exception as e:
        return jsonify(ok=False, error=f"Verify failed: {e}"), 500
    set_setting("tg_bot_token", token)
    try: requests.post(f"https://api.telegram.org/bot{token}/deleteWebhook", json={}, timeout=10)
    except Exception: pass
    # Start poller now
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

@app.route("/admin/api/telegram/save-razorpay", methods=["POST"])
@super_admin_required
def api_tg_save_razorpay():
    d = request.get_json(silent=True) or {}
    key_id = (d.get("key_id") or "").strip()
    key_secret = (d.get("key_secret") or "").strip()
    if key_id: set_setting("razorpay_key_id", key_id)
    if key_secret: set_setting("razorpay_key_secret", key_secret)
    return jsonify(ok=True, key_id_set=bool(get_razorpay_id()), key_secret_set=bool(get_razorpay_secret()))

@app.route("/admin/api/telegram/save-reseller-price", methods=["POST"])
@super_admin_required
def api_tg_save_reseller_price():
    d = request.get_json(silent=True) or {}
    try: price = float(d.get("price") or 149)
    except Exception: price = 149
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
            "✅ <b>Bot is LIVE!</b>\n\nMarketplace bot is running 24/7 via polling."))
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
    res = _tg_send(chat_id, "🧪 <b>Test</b> — Bot is connected and running 24/7.")
    if res and res.get("ok"): return jsonify(ok=True)
    return jsonify(ok=False, error=(res or {}).get("description", "Failed")), 400

@app.route("/admin/api/settings/public-url", methods=["POST"])
@super_admin_required
def api_save_public_url():
    d = request.get_json(silent=True) or {}
    set_setting("public_base_url", (d.get("url") or "").strip().rstrip("/"))
    return jsonify(ok=True)

# ============================================================
#                         LOGIN PAGE
# ============================================================
LOGIN_HTML = r"""<!DOCTYPE html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>SHAYAN_EXPLORER · Secure Login</title>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&display=swap" rel="stylesheet">
<style>
:root{--cyan:#00e5ff;--violet:#8b5cf6;--txt:#e6f0ff;--mut:#7b93b5;--red:#ff4d6d;--green:#22e08a;--bg:#03060d}
*{box-sizing:border-box;margin:0;padding:0}
body{display:flex;align-items:center;justify-content:center;min-height:100vh;padding:20px;
  font-family:'Inter',system-ui,sans-serif;color:var(--txt);
  background:radial-gradient(1000px 700px at 15% 0%,rgba(0,229,255,.16),transparent 60%),
    radial-gradient(900px 600px at 90% 100%,rgba(139,92,246,.2),transparent 60%),var(--bg)}
.wrap{width:100%;max-width:440px}
.card{background:linear-gradient(160deg,rgba(14,26,45,.94),rgba(5,10,20,.97));
  border:1px solid rgba(0,229,255,.22);border-radius:24px;padding:38px 30px;
  box-shadow:0 40px 100px -40px rgba(0,229,255,.65)}
.logo{width:72px;height:72px;margin:0 auto 18px;border-radius:20px;display:grid;place-items:center;
  font-weight:900;font-size:24px;color:#02121a;background:linear-gradient(135deg,#00e5ff,#8b5cf6);
  box-shadow:0 0 46px rgba(0,229,255,.75)}
h1{font-size:22px;text-align:center;letter-spacing:3px;font-weight:900;
  background:linear-gradient(135deg,#fff,#7fe9ff);-webkit-background-clip:text;color:transparent}
.sub{text-align:center;color:var(--mut);font-size:10.5px;letter-spacing:3px;margin:8px 0 30px;font-weight:600}
label{display:block;font-size:10px;letter-spacing:2px;color:var(--mut);margin:16px 0 7px;text-transform:uppercase;font-weight:700}
input{width:100%;padding:14px;border-radius:13px;background:rgba(2,8,16,.85);
  border:1px solid rgba(0,229,255,.2);color:var(--txt);font-size:14px;outline:none;font-family:inherit}
input:focus{border-color:var(--cyan);box-shadow:0 0 0 3px rgba(0,229,255,.15)}
button{width:100%;margin-top:26px;padding:15px;border:0;border-radius:13px;cursor:pointer;
  font-weight:800;letter-spacing:2px;font-size:12.5px;color:#02121a;font-family:inherit;
  background:linear-gradient(135deg,#00e5ff,#3b82f6);box-shadow:0 18px 40px -18px rgba(0,229,255,.9)}
.err{background:rgba(255,77,109,.12);border:1px solid rgba(255,77,109,.4);color:#ffb3c1;
  padding:12px 14px;border-radius:11px;font-size:12.5px;margin-bottom:8px;text-align:center;font-weight:500}
.foot{margin-top:24px;text-align:center;font-size:10px;letter-spacing:2px;color:var(--mut);font-weight:600}
.foot b{color:var(--cyan);font-weight:800}
</style></head><body>
<div class="wrap"><div class="card">
  <div class="logo">SE</div>
  <h1>SHAYAN_EXPLORER</h1>
  <div class="sub">API MARKETPLACE · CONTROL CENTER</div>
  <div class="err" id="errBox" style="display:none">__ERR__</div>
  <form onsubmit="return doLogin(event)" autocomplete="off">
    <label>Username</label>
    <input name="username" id="uName" placeholder="Enter username" required autofocus>
    <label>Password</label>
    <input name="password" id="pWord" type="password" placeholder="Enter password" required>
    <button type="submit">AUTHENTICATE</button>
  </form>
  <div class="foot">DEVELOPED BY · <b>SHAYAN_EXPLORER</b></div>
</div></div>
<script>
async function doLogin(e){
  e.preventDefault();
  const errBox = document.getElementById('errBox');
  errBox.style.display = 'none';
  try {
    const r = await fetch('/admin/login', {
      method: 'POST',
      headers: {'Content-Type': 'application/json', 'Accept': 'application/json'},
      body: JSON.stringify({
        username: document.getElementById('uName').value.trim(),
        password: document.getElementById('pWord').value
      })
    });
    const d = await r.json();
    if(d.ok){ sessionStorage.setItem('auth','1'); location.href = '/admin'; }
    else { errBox.textContent = d.error || 'Login failed'; errBox.style.display = 'block'; }
  } catch(e) {
    errBox.textContent = 'Network error'; errBox.style.display = 'block';
  }
  return false;
}
</script></body></html>"""

# ============================================================
#              DASHBOARD PAGE (with all admin panels)
# ============================================================
DASH_HTML = r"""<!DOCTYPE html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>SHAYAN_EXPLORER · Control Center</title>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&family=JetBrains+Mono:wght@400;700&display=swap" rel="stylesheet">
<style>
:root{--bg:#03060d;--line:rgba(0,229,255,.16);--cyan:#00e5ff;--blue:#3b82f6;
  --violet:#8b5cf6;--green:#22e08a;--red:#ff4d6d;--amber:#ffb020;
  --txt:#e6f0ff;--mut:#7b93b5;--r:16px}
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:'Inter',system-ui,sans-serif;color:var(--txt);background:var(--bg);overflow-x:hidden}
body::before{content:"";position:fixed;inset:0;pointer-events:none;z-index:0;
  background:radial-gradient(1100px 650px at 10% -10%,rgba(0,229,255,.13),transparent 60%),
    radial-gradient(900px 600px at 100% 0%,rgba(139,92,246,.14),transparent 55%)}
.app{position:relative;z-index:2;display:flex;min-height:100vh}
.sidebar{width:250px;flex:0 0 250px;padding:20px 14px;display:flex;flex-direction:column;gap:4px;
  background:linear-gradient(180deg,rgba(8,16,30,.95),rgba(4,9,18,.92));
  border-right:1px solid var(--line);position:sticky;top:0;height:100vh;overflow-y:auto;
  transition:transform .3s;z-index:60}
.side-head{display:flex;gap:12px;align-items:center;padding:6px 6px 16px;border-bottom:1px solid var(--line);margin-bottom:10px}
.logo{width:44px;height:44px;border-radius:13px;display:grid;place-items:center;font-weight:900;
  font-size:15px;color:#02121a;background:linear-gradient(135deg,#00e5ff,#8b5cf6);box-shadow:0 0 26px rgba(0,229,255,.6)}
.side-title{font-size:12.5px;font-weight:800;letter-spacing:1.6px}
.side-sub{font-size:9px;letter-spacing:2px;color:var(--mut);margin-top:3px;font-weight:600}
.nav-item{display:flex;align-items:center;gap:11px;width:100%;padding:11px 13px;border-radius:12px;
  background:transparent;border:1px solid transparent;color:var(--mut);font-size:12.5px;
  font-weight:600;cursor:pointer;text-align:left;transition:.2s;letter-spacing:.3px;font-family:inherit}
.nav-item span{width:20px;text-align:center;font-size:14px}
.nav-item:hover{background:rgba(0,229,255,.07);color:var(--txt)}
.nav-item.active{background:linear-gradient(90deg,rgba(0,229,255,.18),rgba(0,229,255,.02));
  color:#fff;border-color:rgba(0,229,255,.35)}
.side-foot{margin-top:auto;padding-top:14px;border-top:1px solid var(--line);display:flex;flex-direction:column;gap:10px}
.dev{font-size:9.5px;letter-spacing:1.6px;color:var(--mut);text-align:center;font-weight:600}
.dev b{color:var(--cyan);font-size:11px;letter-spacing:1.4px}
.main{flex:1;min-width:0;display:flex;flex-direction:column}
.topbar{display:flex;align-items:center;gap:14px;padding:14px 20px;position:sticky;top:0;z-index:50;
  background:rgba(4,9,18,.82);backdrop-filter:blur(14px);border-bottom:1px solid var(--line)}
.icon-btn{width:40px;height:40px;border-radius:11px;border:1px solid var(--line);
  background:rgba(0,229,255,.07);color:var(--cyan);font-size:17px;cursor:pointer;display:none;place-items:center}
.top-brand{font-size:13px;font-weight:800;letter-spacing:2px}
.top-brand small{display:block;font-size:9px;letter-spacing:2.4px;color:var(--mut);font-weight:600;margin-top:2px}
.top-spacer{flex:1}
.chip{font-size:10px;letter-spacing:1.4px;padding:7px 12px;border-radius:999px;
  border:1px solid rgba(34,224,138,.4);color:var(--green);background:rgba(34,224,138,.09);font-weight:700}
.chip.maint{border-color:rgba(255,176,32,.5);color:var(--amber);background:rgba(255,176,32,.12)}
.content{padding:22px;flex:1}
.view{display:none;animation:fadeIn .4s}
.view.active{display:block}
@keyframes fadeIn{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:none}}
.grid{display:grid;gap:16px}
.g4{grid-template-columns:repeat(4,1fr)}
.g3{grid-template-columns:repeat(3,1fr)}
.card{background:linear-gradient(160deg,rgba(13,24,42,.9),rgba(6,12,24,.88));
  border:1px solid var(--line);border-radius:var(--r);padding:20px;
  box-shadow:0 20px 44px -28px rgba(0,229,255,.55)}
.card h3{margin:0 0 8px;font-size:10.5px;letter-spacing:2px;color:var(--mut);font-weight:700;text-transform:uppercase}
.card .big{font-size:30px;font-weight:900;
  background:linear-gradient(135deg,#fff,#7fe9ff);-webkit-background-clip:text;color:transparent;line-height:1.1}
.card .sub{font-size:11px;color:var(--mut);margin-top:8px;font-weight:500}
.panel{background:linear-gradient(160deg,rgba(11,20,36,.92),rgba(5,10,20,.9));
  border:1px solid var(--line);border-radius:var(--r);padding:20px;margin-top:20px}
.panel-head{display:flex;align-items:center;gap:12px;margin-bottom:16px;flex-wrap:wrap}
.panel-head h2{margin:0;font-size:12px;letter-spacing:2.2px;font-weight:800;color:#eaf6ff}
.panel-head .spacer{flex:1}
.btn{padding:10px 18px;border-radius:11px;border:1px solid rgba(0,229,255,.35);
  background:linear-gradient(135deg,rgba(0,229,255,.2),rgba(59,130,246,.16));
  color:#eaffff;font-size:12px;font-weight:700;letter-spacing:1.1px;cursor:pointer;
  transition:.2s;font-family:inherit}
.btn:hover{transform:translateY(-2px);box-shadow:0 14px 30px -14px rgba(0,229,255,.9)}
.btn:disabled{opacity:.5;cursor:not-allowed}
.btn.ghost{background:transparent;border-color:var(--line);color:var(--mut)}
.btn.ghost:hover{color:#fff;border-color:rgba(0,229,255,.5)}
.btn.red{border-color:rgba(255,77,109,.45);background:rgba(255,77,109,.12);color:#ffb3c1}
.btn.green{border-color:rgba(34,224,138,.45);background:rgba(34,224,138,.12);color:#9ff5cd}
.btn.amber{border-color:rgba(255,176,32,.45);background:rgba(255,176,32,.12);color:#ffd894}
.btn.sm{padding:7px 11px;font-size:10.5px;letter-spacing:.8px}
.btn.loading{color:transparent;pointer-events:none;position:relative}
.btn.loading::after{content:"";position:absolute;inset:0;margin:auto;width:16px;height:16px;
  border:2px solid rgba(255,255,255,.3);border-top-color:#fff;border-radius:50%;animation:spin .7s linear infinite}
@keyframes spin{to{transform:rotate(360deg)}}
input,select,textarea{width:100%;padding:11px 13px;border-radius:11px;background:rgba(2,8,16,.9);
  border:1px solid rgba(0,229,255,.18);color:var(--txt);font-size:13px;outline:none;font-family:inherit}
input:focus,select:focus,textarea:focus{border-color:var(--cyan);box-shadow:0 0 0 3px rgba(0,229,255,.13)}
.search{max-width:280px}
label.fl{display:block;font-size:10px;letter-spacing:1.6px;color:var(--mut);margin:14px 0 6px;text-transform:uppercase;font-weight:700}
.tbl-wrap{overflow-x:auto;border-radius:12px;border:1px solid rgba(0,229,255,.1)}
table{width:100%;border-collapse:collapse;font-size:12.3px;min-width:760px}
th{text-align:left;padding:12px;font-size:9.6px;letter-spacing:1.7px;color:var(--mut);
  text-transform:uppercase;background:rgba(0,229,255,.05);border-bottom:1px solid var(--line);
  white-space:nowrap;font-weight:800}
td{padding:12px;border-bottom:1px solid rgba(0,229,255,.07);vertical-align:middle}
tr:hover td{background:rgba(0,229,255,.04)}
.mono{font-family:'JetBrains Mono',monospace;font-size:11.4px;color:#9de8ff;word-break:break-all;font-weight:500}
.badge{display:inline-block;padding:4px 10px;border-radius:999px;font-size:9.5px;letter-spacing:1.1px;font-weight:800;text-transform:uppercase}
.b-active{background:rgba(34,224,138,.14);color:var(--green);border:1px solid rgba(34,224,138,.35)}
.b-susp{background:rgba(255,176,32,.13);color:var(--amber);border:1px solid rgba(255,176,32,.35)}
.b-exp{background:rgba(255,77,109,.13);color:var(--red);border:1px solid rgba(255,77,109,.35)}
.b-pending{background:rgba(255,176,32,.13);color:var(--amber);border:1px solid rgba(255,176,32,.35)}
.acts{display:flex;gap:6px;flex-wrap:wrap}
.modal{position:fixed;inset:0;z-index:200;display:none;align-items:center;justify-content:center;
  padding:18px;background:rgba(2,6,14,.85);backdrop-filter:blur(7px)}
.modal.show{display:flex}
.modal-box{width:100%;max-width:660px;max-height:90vh;overflow-y:auto;border-radius:20px;padding:26px;
  background:linear-gradient(160deg,rgba(13,24,42,.98),rgba(5,10,20,.99));
  border:1px solid rgba(0,229,255,.3);box-shadow:0 50px 110px -40px rgba(0,229,255,.85)}
.modal-box h2{margin:0 0 4px;font-size:15px;letter-spacing:2px}
.modal-box p.hint{margin:0 0 8px;font-size:11px;color:var(--mut)}
.row2{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.toolgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(168px,1fr));gap:8px;max-height:210px;
  overflow-y:auto;padding:10px;border-radius:12px;background:rgba(2,8,16,.6);border:1px solid rgba(0,229,255,.12)}
.tool-item{display:flex;align-items:center;gap:8px;padding:7px 9px;border-radius:9px;cursor:pointer;
  font-size:11.4px;color:var(--mut)}
.tool-item:hover{background:rgba(0,229,255,.07);color:var(--txt)}
.tool-item input{width:15px;height:15px;accent-color:#00e5ff}
.quick{display:flex;gap:6px;flex-wrap:wrap;margin-top:8px}
.empty{padding:30px;text-align:center;color:var(--mut);font-size:12px}
#toasts{position:fixed;top:16px;right:16px;z-index:999;display:flex;flex-direction:column;gap:9px;max-width:340px}
.toast{padding:13px 18px;border-radius:13px;font-size:12.5px;font-weight:600;
  background:rgba(9,18,32,.97);border:1px solid rgba(0,229,255,.35);color:#dff7ff;
  box-shadow:0 20px 44px -20px rgba(0,229,255,.9);animation:slideIn .3s}
.toast::before{content:"ℹ";font-size:16px;margin-right:6px}
.toast.err{border-color:rgba(255,77,109,.55);color:#ffc2cc}
.toast.err::before{content:"✕"}
.toast.ok{border-color:rgba(34,224,138,.55);color:#a8f7d2}
.toast.ok::before{content:"✓"}
@keyframes slideIn{from{opacity:0;transform:translateX(30px)}to{opacity:1;transform:none}}
.copy-inline{padding:5px 9px;border-radius:7px;border:1px solid rgba(0,229,255,.35);
  background:rgba(0,229,255,.09);color:#8ce8ff;font-size:10px;font-weight:800;cursor:pointer;font-family:inherit;white-space:nowrap}
.copy-inline:hover{background:rgba(0,229,255,.22);color:#fff}
.toggle{position:relative;display:inline-block;width:50px;height:26px}
.toggle input{display:none}
.toggle .slider{position:absolute;inset:0;border-radius:26px;background:rgba(255,77,109,.3);
  transition:.3s;cursor:pointer;border:1px solid rgba(255,77,109,.4)}
.toggle .slider:before{content:"";position:absolute;width:20px;height:20px;border-radius:50%;background:#fff;
  top:2px;left:2px;transition:.3s}
.toggle input:checked + .slider{background:rgba(34,224,138,.4);border-color:rgba(34,224,138,.5)}
.toggle input:checked + .slider:before{transform:translateX(24px)}
@media(max-width:1100px){.g4{grid-template-columns:repeat(2,1fr)}.g3{grid-template-columns:repeat(2,1fr)}}
@media(max-width:860px){
  .sidebar{position:fixed;left:0;top:0;height:100vh;transform:translateX(-105%)}
  .sidebar.open{transform:translateX(0)}
  .icon-btn{display:grid}
  .content{padding:14px}
  .g4,.g3{grid-template-columns:1fr}
  .row2{grid-template-columns:1fr}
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
    <button class="nav-item" data-view="products"><span>📦</span> API Products</button>
    <button class="nav-item" data-view="users"><span>👥</span> Customers</button>
    <button class="nav-item" data-view="orders"><span>🛒</span> Orders</button>
    <button class="nav-item" data-view="resellers"><span>💼</span> Resellers</button>
    <button class="nav-item" data-view="tutorials"><span>🎬</span> Tutorials</button>
    <button class="nav-item" data-view="logs"><span>▤</span> Request Logs</button>
    <button class="nav-item" data-view="docs"><span>❰❱</span> API Docs</button>
    <button class="nav-item" data-view="settings"><span>⚙️</span> Bot Settings</button>
    <div class="side-foot">
      <div class="dev">DEVELOPED BY<br><b>SHAYAN_EXPLORER</b></div>
      <a class="btn ghost" href="/admin/logout" onclick="sessionStorage.removeItem('auth')" style="text-align:center;text-decoration:none">LOGOUT</a>
    </div>
  </aside>
  <div class="main">
    <header class="topbar">
      <button class="icon-btn" id="menuBtn">☰</button>
      <div class="top-brand">CONTROL CENTER<small>SHAYAN_EXPLORER · API MARKETPLACE</small></div>
      <div class="top-spacer"></div>
      <div class="chip" id="statusChip">● ONLINE</div>
    </header>
    <div class="content">

      <!-- OVERVIEW -->
      <section class="view active" id="view-overview">
        <div class="grid g4">
          <div class="card"><h3>Total Users</h3><div class="big" id="s-users">—</div><div class="sub" id="s-users-sub">&nbsp;</div></div>
          <div class="card"><h3>Total Orders</h3><div class="big" id="s-orders">—</div><div class="sub" id="s-orders-sub">&nbsp;</div></div>
          <div class="card"><h3>Total Revenue</h3><div class="big" id="s-revenue">—</div><div class="sub" id="s-revenue-sub">&nbsp;</div></div>
          <div class="card"><h3>Wallet Deposits</h3><div class="big" id="s-wallet">—</div><div class="sub">lifetime</div></div>
        </div>
        <div class="grid g4" style="margin-top:16px">
          <div class="card"><h3>Total Keys</h3><div class="big" id="s-keys">—</div><div class="sub" id="s-keys-sub">&nbsp;</div></div>
          <div class="card"><h3>Active Keys</h3><div class="big" id="s-active">—</div><div class="sub">usable now</div></div>
          <div class="card"><h3>Resellers</h3><div class="big" id="s-resellers">—</div><div class="sub" id="s-resellers-sub">&nbsp;</div></div>
          <div class="card"><h3>Today Revenue</h3><div class="big" id="s-today-rev">—</div><div class="sub" id="s-today-orders">&nbsp;</div></div>
        </div>
        <div class="panel">
          <div class="panel-head">
            <h2>⚡ QUICK ACTIONS</h2><div class="spacer"></div>
            <button class="btn ghost sm" onclick="loadOverview()">REFRESH</button>
          </div>
          <div style="display:flex;gap:10px;flex-wrap:wrap">
            <button class="btn" onclick="showView('settings')">⚙️ BOT SETTINGS</button>
            <button class="btn ghost" onclick="showView('products')">📦 MANAGE PRODUCTS</button>
            <button class="btn ghost" onclick="showView('users')">👥 CUSTOMERS</button>
            <button class="btn ghost" onclick="showView('orders')">🛒 ORDERS</button>
            <button class="btn ghost" onclick="showView('resellers')">💼 RESELLERS</button>
            <button class="btn ghost" onclick="showView('tutorials')">🎬 TUTORIALS</button>
          </div>
        </div>
      </section>

      <!-- KEYS -->
      <section class="view" id="view-keys">
        <div class="panel" style="margin-top:0">
          <div class="panel-head">
            <h2>API KEYS</h2><div class="spacer"></div>
            <input class="search" id="keySearch" placeholder="Search..." oninput="loadKeys()">
            <button class="btn" onclick="openKeyModal()">+ GENERATE KEY</button>
          </div>
          <div class="tbl-wrap"><table>
            <thead><tr><th>Key</th><th>Name</th><th>Tools</th><th>Expiry</th><th>Used/Limit</th><th>Price</th><th>Status</th><th>Actions</th></tr></thead>
            <tbody id="keysBody"><tr><td colspan="8" class="empty">Loading…</td></tr></tbody>
          </table></div>
        </div>
      </section>

      <!-- PRODUCTS -->
      <section class="view" id="view-products">
        <div class="panel" style="margin-top:0">
          <div class="panel-head">
            <h2>API PRODUCTS</h2><div class="spacer"></div>
            <button class="btn" onclick="openProductModal()">+ ADD PRODUCT</button>
          </div>
          <div class="tbl-wrap"><table>
            <thead><tr><th>ID</th><th>Name</th><th>Endpoints</th><th>1D</th><th>1W</th><th>1M</th><th>3M</th><th>LT</th><th>Status</th><th>Actions</th></tr></thead>
            <tbody id="productsBody"><tr><td colspan="10" class="empty">Loading…</td></tr></tbody>
          </table></div>
        </div>
      </section>

      <!-- USERS -->
      <section class="view" id="view-users">
        <div class="panel" style="margin-top:0">
          <div class="panel-head">
            <h2>CUSTOMERS</h2><div class="spacer"></div>
            <input class="search" id="userSearch" placeholder="Search tg_id / username..." oninput="loadUsers()">
            <button class="btn ghost" onclick="loadUsers()">REFRESH</button>
          </div>
          <div class="tbl-wrap"><table>
            <thead><tr><th>TG ID</th><th>Username</th><th>Name</th><th>Wallet</th><th>Reseller</th><th>Joined</th><th>Actions</th></tr></thead>
            <tbody id="usersBody"><tr><td colspan="7" class="empty">Loading…</td></tr></tbody>
          </table></div>
        </div>
      </section>

      <!-- ORDERS -->
      <section class="view" id="view-orders">
        <div class="panel" style="margin-top:0">
          <div class="panel-head">
            <h2>ORDERS</h2><div class="spacer"></div>
            <input class="search" id="orderSearch" placeholder="Search..." oninput="loadOrders()">
            <button class="btn ghost" onclick="loadOrders()">REFRESH</button>
          </div>
          <div class="tbl-wrap"><table>
            <thead><tr><th>ID</th><th>User</th><th>Product</th><th>Plan</th><th>Amount</th><th>Key</th><th>Expiry</th><th>Date</th></tr></thead>
            <tbody id="ordersBody"><tr><td colspan="8" class="empty">Loading…</td></tr></tbody>
          </table></div>
        </div>
      </section>

      <!-- RESELLERS -->
      <section class="view" id="view-resellers">
        <div class="panel" style="margin-top:0">
          <div class="panel-head">
            <h2>RESELLERS</h2><div class="spacer"></div>
            <button class="btn ghost" onclick="loadResellers()">REFRESH</button>
          </div>
          <div class="tbl-wrap"><table>
            <thead><tr><th>TG ID</th><th>Username</th><th>Wallet</th><th>Status</th><th>Joined</th><th>Actions</th></tr></thead>
            <tbody id="resellersBody"><tr><td colspan="6" class="empty">Loading…</td></tr></tbody>
          </table></div>
        </div>
      </section>

      <!-- TUTORIALS -->
      <section class="view" id="view-tutorials">
        <div class="panel" style="margin-top:0">
          <div class="panel-head">
            <h2>TUTORIAL VIDEOS</h2><div class="spacer"></div>
            <button class="btn ghost" onclick="loadTutorials()">REFRESH</button>
          </div>
          <p style="font-size:11.5px;color:var(--mut);margin-bottom:14px">
            💡 Upload tutorial videos via the Telegram bot — just send a video message while logged in as admin chat. They are saved automatically.
          </p>
          <div id="tutorialsBody"><div class="empty">Loading…</div></div>
        </div>
      </section>

      <!-- LOGS -->
      <section class="view" id="view-logs">
        <div class="panel" style="margin-top:0">
          <div class="panel-head">
            <h2>REQUEST LOGS</h2><div class="spacer"></div>
            <input class="search" id="logSearch" placeholder="Search..." oninput="loadLogs()">
            <button class="btn ghost" onclick="loadLogs()">REFRESH</button>
          </div>
          <div class="tbl-wrap"><table>
            <thead><tr><th>Time</th><th>Key</th><th>Tool</th><th>Query</th><th>IP</th><th>Status</th></tr></thead>
            <tbody id="logsBody"><tr><td colspan="6" class="empty">Loading…</td></tr></tbody>
          </table></div>
        </div>
      </section>

      <!-- DOCS -->
      <section class="view" id="view-docs">
        <div class="panel" style="margin-top:0">
          <div class="panel-head">
            <h2>API DOCS</h2><div class="spacer"></div>
            <button class="btn ghost sm" onclick="copyBaseUrl()">COPY BASE URL</button>
          </div>
          <p style="font-size:11.5px;color:var(--mut);margin-bottom:14px">
            Base URL: <span class="mono" id="baseUrl"></span> · Pass your key as <b>key</b> query parameter.
          </p>
          <div id="docsList"></div>
        </div>
      </section>

      <!-- SETTINGS -->
      <section class="view" id="view-settings">
        <div class="panel" style="margin-top:0">
          <div class="panel-head"><h2>⚙️ BOT SETTINGS</h2></div>

          <div style="padding:14px;border-radius:12px;background:rgba(0,229,255,.06);border:1px solid rgba(0,229,255,.15);margin-bottom:16px">
            <div style="display:flex;align-items:center;gap:14px">
              <div><b style="color:var(--cyan)">🔧 MAINTENANCE MODE</b><br>
                <span style="font-size:11px;color:var(--mut)">Turn ON to hide menus & block API calls</span></div>
              <div class="spacer" style="flex:1"></div>
              <label class="toggle"><input type="checkbox" id="maintToggle" onchange="toggleMaintenance()"><span class="slider"></span></label>
            </div>
          </div>

          <label class="fl">🤖 BOT TOKEN (from @BotFather)</label>
          <div style="display:flex;gap:8px">
            <input id="tgToken" placeholder="123456:ABC-DEF..." type="password">
            <button class="btn" onclick="saveTgToken(this)">SAVE & VERIFY</button>
          </div>
          <div id="tgTokenStatus" style="font-size:11px;color:var(--mut);margin-top:6px">&nbsp;</div>

          <label class="fl">💬 ADMIN CHAT ID (from @userinfobot)</label>
          <div style="display:flex;gap:8px">
            <input id="tgChat" placeholder="123456789">
            <button class="btn" onclick="saveTgChat(this)">SAVE</button>
          </div>

          <label class="fl">📢 CHANNEL ID (optional — purchase notifications)</label>
          <div style="display:flex;gap:8px">
            <input id="tgChannel" placeholder="-1001234567890">
            <button class="btn" onclick="saveTgChannel(this)">SAVE</button>
          </div>

          <label class="fl">🆘 SUPPORT USERNAME</label>
          <div style="display:flex;gap:8px">
            <input id="supportUser" placeholder="asgardx5">
            <button class="btn" onclick="saveSupport(this)">SAVE</button>
          </div>

          <label class="fl">💰 RESELLER MONTHLY PRICE (₹)</label>
          <div style="display:flex;gap:8px">
            <input id="resellerPrice" type="number" placeholder="149" value="149">
            <button class="btn" onclick="saveResellerPrice(this)">SAVE</button>
          </div>

          <label class="fl">🌐 PUBLIC BASE URL</label>
          <div style="display:flex;gap:8px">
            <input id="publicUrl" placeholder="https://your-app.up.railway.app">
            <button class="btn" onclick="savePublicUrl(this)">SAVE</button>
          </div>

          <hr style="margin:20px 0;border:0;border-top:1px solid var(--line)">
          <h3 style="font-size:12px;letter-spacing:2px;margin-bottom:12px;color:var(--cyan)">💳 RAZORPAY PAYMENT GATEWAY</h3>
          <label class="fl">RAZORPAY KEY ID</label>
          <input id="rpKeyId" placeholder="rzp_live_... or rzp_test_...">
          <label class="fl">RAZORPAY KEY SECRET</label>
          <input id="rpKeySecret" placeholder="Your secret key" type="password">
          <div style="margin-top:10px"><button class="btn green" onclick="saveRazorpay(this)">SAVE RAZORPAY KEYS</button></div>
          <div style="font-size:11px;color:var(--mut);margin-top:8px">
            💡 Get keys from <b>Razorpay Dashboard → Settings → API Keys</b>. QR codes will be generated automatically for Add Fund.
          </div>

          <hr style="margin:20px 0;border:0;border-top:1px solid var(--line)">
          <h3 style="font-size:12px;letter-spacing:2px;margin-bottom:12px;color:var(--cyan)">🚀 BOT CONTROL</h3>
          <div style="display:flex;gap:10px;flex-wrap:wrap">
            <button class="btn green" onclick="installBot(this)">▶ START 24/7 BOT (POLLING)</button>
            <button class="btn ghost" onclick="testBot(this)">🧪 SEND TEST</button>
            <button class="btn ghost" onclick="showTgStatus()">📊 STATUS</button>
          </div>
          <div id="botStatus" style="font-size:11px;color:var(--mut);margin-top:10px">&nbsp;</div>
        </div>
      </section>

    </div>
  </div>
</div>

<!-- Modals -->
<div class="modal" id="keyModal"><div class="modal-box">
  <h2 id="modalTitle">GENERATE API KEY</h2>
  <p class="hint">Custom or auto-generated key</p>
  <label class="fl">API Key</label>
  <div style="display:flex;gap:8px"><input id="kKey" placeholder="Leave empty for auto"><button class="btn ghost" onclick="randomKey()">🎲 RANDOM</button></div>
  <label class="fl">Name</label><input id="kName" placeholder="customer name">
  <label class="fl">By (developer name)</label><input id="kByName" placeholder="SHAYAN_EXPLORER">
  <div class="row2">
    <div><label class="fl">Req Limit (0=unlimited)</label><input id="kLimit" type="number" value="0"></div>
    <div><label class="fl">Price (₹)</label><input id="kPrice" type="number" value="0"></div>
  </div>
  <label class="fl">Expiry</label><input id="kExpiry" type="datetime-local">
  <div class="quick">
    <button class="btn ghost sm" onclick="setExpiry(3600000)">+1h</button>
    <button class="btn ghost sm" onclick="setExpiry(86400000)">+1d</button>
    <button class="btn ghost sm" onclick="setExpiry(604800000)">+7d</button>
    <button class="btn ghost sm" onclick="setExpiry(2592000000)">+30d</button>
  </div>
  <label class="fl">Allowed Tools</label>
  <div class="toolgrid" id="toolGrid"></div>
  <label class="fl">Note</label><input id="kNote" placeholder="optional">
  <div style="display:flex;gap:10px;margin-top:20px">
    <button class="btn" style="flex:1" id="saveKeyBtn" onclick="saveKey()">SAVE</button>
    <button class="btn ghost" onclick="closeModal('keyModal')">CANCEL</button>
  </div>
</div></div>

<div class="modal" id="productModal"><div class="modal-box">
  <h2 id="pModalTitle">ADD API PRODUCT</h2>
  <p class="hint">This will appear in the bot's API Shop</p>
  <label class="fl">Name</label><input id="pName" placeholder="e.g. Instagram Info API">
  <label class="fl">Description</label><input id="pDesc" placeholder="Brief description">
  <label class="fl">Endpoints (comma separated tool IDs)</label>
  <input id="pEndpoints" placeholder="insta,email,number · or 'all'">
  <div class="row2">
    <div><label class="fl">1 Day ₹</label><input id="p1d" type="number" value="0"></div>
    <div><label class="fl">1 Week ₹</label><input id="p1w" type="number" value="0"></div>
  </div>
  <div class="row2">
    <div><label class="fl">1 Month ₹</label><input id="p1m" type="number" value="0"></div>
    <div><label class="fl">3 Months ₹</label><input id="p3m" type="number" value="0"></div>
  </div>
  <label class="fl">Lifetime ₹</label><input id="pLt" type="number" value="0">
  <div style="display:flex;gap:10px;margin-top:20px">
    <button class="btn" style="flex:1" id="saveProductBtn" onclick="saveProduct()">SAVE</button>
    <button class="btn ghost" onclick="closeModal('productModal')">CANCEL</button>
  </div>
</div></div>

<div class="modal" id="fundModal"><div class="modal-box">
  <h2 id="fundTitle">ADD FUND</h2>
  <p class="hint">Manually adjust a user's wallet balance</p>
  <label class="fl">Telegram ID</label><input id="fTgId" type="number" placeholder="e.g. 123456789">
  <label class="fl">Amount (₹)</label><input id="fAmount" type="number" min="1" placeholder="100">
  <label class="fl">Action</label>
  <select id="fAction"><option value="add">➕ Add Fund</option><option value="deduct">➖ Remove Fund</option></select>
  <div style="display:flex;gap:10px;margin-top:20px">
    <button class="btn" style="flex:1" onclick="submitFund(this)">SUBMIT</button>
    <button class="btn ghost" onclick="closeModal('fundModal')">CANCEL</button>
  </div>
</div></div>

<script>
if (!sessionStorage.getItem('auth')) location.replace('/admin/login');
const $ = s => document.querySelector(s);
const $$ = s => Array.from(document.querySelectorAll(s));
const esc = s => String(s==null?'':s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

function toast(msg, type='ok'){
  const d = document.createElement('div'); d.className = 'toast ' + type; d.textContent = msg;
  $('#toasts').appendChild(d);
  setTimeout(()=>{ d.style.opacity='0'; d.style.transition='.3s'; }, 2600);
  setTimeout(()=> d.remove(), 3000);
}
async function jget(url){
  const r = await fetch(url, {credentials:'same-origin'});
  if(r.status === 401){ sessionStorage.removeItem('auth'); location.replace('/admin/login'); return null; }
  try { return await r.json(); } catch(e){ return {ok:false, error:'Bad response'}; }
}
async function jsend(url, method, body, btn){
  if(btn){ btn.classList.add('loading'); btn.disabled = true; }
  try {
    const r = await fetch(url, { method, credentials:'same-origin', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body||{}) });
    if(r.status === 401){ sessionStorage.removeItem('auth'); location.replace('/admin/login'); return null; }
    try { return await r.json(); } catch(e){ return {ok:false, error:'Bad response'}; }
  } finally { if(btn){ btn.classList.remove('loading'); btn.disabled = false; } }
}
async function copyText(t){
  try { await navigator.clipboard.writeText(t); toast('Copied ✅'); } catch(e){
    const ta = document.createElement('textarea'); ta.value=t; document.body.appendChild(ta); ta.select();
    document.execCommand('copy'); ta.remove(); toast('Copied ✅');
  }
}

const sidebar = $('#sidebar');
$('#menuBtn').addEventListener('click', ()=> sidebar.classList.toggle('open'));
$$('.nav-item').forEach(b => b.addEventListener('click', ()=> showView(b.dataset.view)));

function showView(name){
  $$('.view').forEach(v => v.classList.toggle('active', v.id === 'view-'+name));
  $$('.nav-item').forEach(n => n.classList.toggle('active', n.dataset.view === name));
  sidebar.classList.remove('open');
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
  $('#s-keys-sub').textContent = d.suspended_keys + ' suspended · ' + d.expired_keys + ' expired';
  $('#s-active').textContent = d.active_keys;
  $('#s-resellers').textContent = d.total_resellers;
  $('#s-resellers-sub').textContent = d.pending_resellers + ' pending';
  $('#s-today-rev').textContent = '₹' + (d.today_revenue||0).toFixed(2);
  $('#s-today-orders').textContent = d.today_orders + ' orders today';
  const chip = $('#statusChip');
  if(d.maintenance){ chip.classList.add('maint'); chip.textContent = '● MAINTENANCE'; }
  else { chip.classList.remove('maint'); chip.textContent = '● ONLINE'; }
}

async function loadKeys(){
  const q = $('#keySearch').value.trim();
  const d = await jget('/admin/api/keys?q=' + encodeURIComponent(q));
  if(!d || !d.ok) return;
  const tb = $('#keysBody');
  if(!d.keys.length){ tb.innerHTML = '<tr><td colspan="8" class="empty">No keys yet</td></tr>'; return; }
  tb.innerHTML = d.keys.map(k => {
    let badge = '<span class="badge b-active">ACTIVE</span>';
    if(k.expired) badge = '<span class="badge b-exp">EXPIRED</span>';
    else if(k.status !== 'active') badge = '<span class="badge b-susp">SUSPENDED</span>';
    const exp = k.expires_at ? (new Date(k.expires_at).toLocaleString() + ' (' + esc(k.expires_human) + ')') : 'Never';
    const lim = k.req_limit > 0 ? (k.req_count + ' / ' + k.req_limit) : (k.req_count + ' / ∞');
    const tools = k.tools === 'all' ? '<b style="color:#22e08a">ALL</b>' : esc(k.tools);
    return '<tr>' +
      '<td><span class="mono">'+esc(k.key)+'</span></td>' +
      '<td>'+esc(k.name)+'</td>' +
      '<td style="font-size:10.6px;max-width:170px">'+tools+'</td>' +
      '<td style="font-size:10.6px">'+exp+'</td>' +
      '<td>'+esc(lim)+'</td>' +
      '<td>₹'+(k.price||0)+'</td>' +
      '<td>'+badge+'</td>' +
      '<td><div class="acts">' +
        '<button class="btn ghost sm" data-act="copy" data-key="'+esc(k.key)+'">COPY</button>' +
        '<button class="btn ghost sm" data-act="edit" data-id="'+k.id+'">EDIT</button>' +
        '<button class="btn amber sm" data-act="reset" data-id="'+k.id+'">RESET</button>' +
        '<button class="btn green sm" data-act="toggle" data-id="'+k.id+'" data-status="'+k.status+'">'+(k.status==='active'?'SUSP':'UNSUSP')+'</button>' +
        '<button class="btn red sm" data-act="del" data-id="'+k.id+'">DEL</button>' +
      '</div></td></tr>';
  }).join('');
}

$('#keysBody').addEventListener('click', async (e) => {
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
    toast(r && r.ok ? 'Reset' : 'Failed', r && r.ok ? 'ok' : 'err'); loadKeys(); return;
  }
  if(act === 'toggle'){
    const newStatus = btn.dataset.status === 'active' ? 'suspended' : 'active';
    const r = await jsend('/admin/api/keys/'+btn.dataset.id, 'PATCH', {status:newStatus}, btn);
    toast(r && r.ok ? 'Updated' : 'Failed', r && r.ok ? 'ok' : 'err'); loadKeys(); return;
  }
  if(act === 'del'){
    if(!confirm('Delete key permanently?')) return;
    const r = await jsend('/admin/api/keys/'+btn.dataset.id, 'DELETE', {}, btn);
    toast(r && r.ok ? 'Deleted' : 'Failed', r && r.ok ? 'ok' : 'err'); loadKeys(); return;
  }
});

let EDIT_ID = null;
function setExpiry(offsetMs){
  const d = new Date(Date.now() + offsetMs);
  const p = n => String(n).padStart(2,'0');
  $('#kExpiry').value = d.getFullYear()+'-'+p(d.getMonth()+1)+'-'+p(d.getDate())+'T'+p(d.getHours())+':'+p(d.getMinutes());
}
function localDateTimeToMs(s){
  if(!s) return NaN;
  const [dp, tp] = s.split('T'); if(!dp || !tp) return NaN;
  const [y, mo, d] = dp.split('-').map(Number);
  const bits = tp.split(':').map(Number);
  return new Date(y, mo-1, d, bits[0]||0, bits[1]||0, 0, 0).getTime();
}
function randomKey(){
  const chars = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'; let out = 'FT-';
  for(let i=0;i<16;i++) out += chars[Math.floor(Math.random()*chars.length)];
  $('#kKey').value = out;
}
async function openKeyModal(k){
  EDIT_ID = k ? k.id : null;
  $('#modalTitle').textContent = k ? 'EDIT KEY' : 'GENERATE KEY';
  $('#kKey').value = k ? k.key : '';
  $('#kKey').disabled = !!k;
  $('#kName').value = k ? (k.name||'') : '';
  $('#kByName').value = k ? (k.by_name||'') : '';
  $('#kLimit').value = k ? (k.req_limit||0) : 0;
  $('#kPrice').value = k ? (k.price||0) : 0;
  $('#kNote').value = k ? (k.note||'') : '';
  if(k && k.expires_ms){ const d = new Date(k.expires_ms); const p=n=>String(n).padStart(2,'0');
    $('#kExpiry').value = d.getFullYear()+'-'+p(d.getMonth()+1)+'-'+p(d.getDate())+'T'+p(d.getHours())+':'+p(d.getMinutes());
  } else setExpiry(86400000);
  const td = await jget('/admin/api/tools');
  const allTools = td.tools || [];
  const sel = k ? (k.tools||'all').split(',') : ['all'];
  const all = sel.includes('all');
  $('#toolGrid').innerHTML = allTools.map(t =>
    '<label class="tool-item"><input type="checkbox" class="toolChk" value="'+esc(t.id)+'"'+((all||sel.includes(t.id))?' checked':'')+'> '+esc(t.label)+'</label>'
  ).join('');
  $('#keyModal').classList.add('show'); document.body.style.overflow = 'hidden';
}
async function saveKey(){
  const tools = $$('.toolChk').filter(b => b.checked).map(b => b.value);
  if(!tools.length) return toast('Select at least one tool', 'err');
  const expVal = $('#kExpiry').value;
  if(!expVal) return toast('Expiry required', 'err');
  const expires_ms = localDateTimeToMs(expVal);
  if(isNaN(expires_ms) || expires_ms <= Date.now()) return toast('Expiry must be future', 'err');
  const payload = { name: $('#kName').value.trim(), by_name: $('#kByName').value.trim(),
    tools: tools, expires_ms: expires_ms, req_limit: parseInt($('#kLimit').value||'0')||0,
    price: parseFloat($('#kPrice').value||'0')||0, note: $('#kNote').value.trim() };
  const btn = $('#saveKeyBtn');
  let r;
  if(EDIT_ID) r = await jsend('/admin/api/keys/'+EDIT_ID, 'PATCH', payload, btn);
  else { payload.key = $('#kKey').value.trim(); r = await jsend('/admin/api/keys', 'POST', payload, btn); }
  if(r && r.ok){ toast(EDIT_ID?'Updated':'Generated'); closeModal('keyModal'); loadKeys(); }
  else toast(r && r.error || 'Failed', 'err');
}

/* ========== PRODUCTS ========== */
let PEDIT_ID = null;
async function loadProducts(){
  const d = await jget('/admin/api/products');
  if(!d || !d.ok) return;
  const tb = $('#productsBody');
  if(!d.products.length){ tb.innerHTML = '<tr><td colspan="10" class="empty">No products yet</td></tr>'; return; }
  tb.innerHTML = d.products.map(p => '<tr>' +
    '<td>'+p.id+'</td><td><b>'+esc(p.name)+'</b></td>' +
    '<td style="font-size:10.5px;max-width:160px">'+esc(p.endpoints||'all')+'</td>' +
    '<td>₹'+(p.price_1d||0)+'</td><td>₹'+(p.price_1w||0)+'</td><td>₹'+(p.price_1m||0)+'</td>' +
    '<td>₹'+(p.price_3m||0)+'</td><td>₹'+(p.price_lt||0)+'</td>' +
    '<td>'+(p.status==='active'?'<span class="badge b-active">ACTIVE</span>':'<span class="badge b-susp">'+esc(p.status)+'</span>')+'</td>' +
    '<td><div class="acts">' +
      '<button class="btn ghost sm" data-act="edit" data-id="'+p.id+'">EDIT</button>' +
      '<button class="btn amber sm" data-act="toggle" data-id="'+p.id+'">TOGGLE</button>' +
      '<button class="btn red sm" data-act="del" data-id="'+p.id+'">DEL</button>' +
    '</div></td></tr>').join('');
}
$('#productsBody').addEventListener('click', async e => {
  const btn = e.target.closest('button[data-act]'); if(!btn) return;
  if(btn.dataset.act === 'edit'){
    const d = await jget('/admin/api/products');
    const p = d.products.find(x => String(x.id) === btn.dataset.id);
    if(p) openProductModal(p); return;
  }
  if(btn.dataset.act === 'toggle'){
    const d = await jget('/admin/api/products');
    const p = d.products.find(x => String(x.id) === btn.dataset.id);
    if(!p) return;
    const newStatus = p.status === 'active' ? 'inactive' : 'active';
    const r = await jsend('/admin/api/products/'+p.id, 'PATCH', {status:newStatus}, btn);
    toast(r&&r.ok?'Updated':'Failed', r&&r.ok?'ok':'err'); loadProducts(); return;
  }
  if(btn.dataset.act === 'del'){
    if(!confirm('Delete product?')) return;
    const r = await jsend('/admin/api/products/'+btn.dataset.id, 'DELETE', {}, btn);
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
  $('#productModal').classList.add('show'); document.body.style.overflow = 'hidden';
}
async function saveProduct(){
  const payload = {
    name: $('#pName').value.trim(), description: $('#pDesc').value.trim(),
    endpoints: $('#pEndpoints').value.trim() || 'all',
    price_1d: parseFloat($('#p1d').value)||0, price_1w: parseFloat($('#p1w').value)||0,
    price_1m: parseFloat($('#p1m').value)||0, price_3m: parseFloat($('#p3m').value)||0,
    price_lt: parseFloat($('#pLt').value)||0
  };
  if(!payload.name) return toast('Name required', 'err');
  const btn = $('#saveProductBtn');
  let r;
  if(PEDIT_ID) r = await jsend('/admin/api/products/'+PEDIT_ID, 'PATCH', payload, btn);
  else r = await jsend('/admin/api/products', 'POST', payload, btn);
  if(r && r.ok){ toast('Saved'); closeModal('productModal'); loadProducts(); }
  else toast(r && r.error || 'Failed', 'err');
}

/* ========== USERS ========== */
async function loadUsers(){
  const q = $('#userSearch').value.trim();
  const d = await jget('/admin/api/users?q=' + encodeURIComponent(q));
  if(!d || !d.ok) return;
  const tb = $('#usersBody');
  if(!d.users.length){ tb.innerHTML = '<tr><td colspan="7" class="empty">No users yet</td></tr>'; return; }
  tb.innerHTML = d.users.map(u => '<tr>' +
    '<td><span class="mono">'+u.tg_id+'</span></td>' +
    '<td>'+(u.username ? '@'+esc(u.username) : '<span style="color:#7b93b5">N/A</span>')+'</td>' +
    '<td>'+esc(u.first_name||'')+'</td>' +
    '<td><b style="color:var(--green)">₹'+(u.wallet||0).toFixed(2)+'</b></td>' +
    '<td>'+(u.reseller_status==='approved'?'<span class="badge b-active">APPROVED</span>':
      u.reseller_status==='pending'?'<span class="badge b-pending">PENDING</span>':
      u.reseller_status==='rejected'?'<span class="badge b-exp">REJECTED</span>':'<span style="color:#7b93b5">—</span>')+'</td>' +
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
  if(!payload.tg_id || !payload.amount) return toast('Fill all fields', 'err');
  const r = await jsend('/admin/api/users/fund', 'POST', payload, btn);
  if(r && r.ok){ toast('Updated · new balance: ₹'+r.wallet); closeModal('fundModal'); loadUsers(); }
  else toast(r && r.error || 'Failed', 'err');
}

/* ========== ORDERS ========== */
async function loadOrders(){
  const q = $('#orderSearch').value.trim();
  const d = await jget('/admin/api/orders?q=' + encodeURIComponent(q));
  if(!d || !d.ok) return;
  const tb = $('#ordersBody');
  if(!d.orders.length){ tb.innerHTML = '<tr><td colspan="8" class="empty">No orders yet</td></tr>'; return; }
  tb.innerHTML = d.orders.map(o => {
    const exp = o.expires_at ? new Date(o.expires_at).toLocaleDateString() : 'Lifetime';
    return '<tr>' +
      '<td>#'+o.id+'</td>' +
      '<td>'+(o.username ? '@'+esc(o.username) : o.tg_id)+'</td>' +
      '<td><b>'+esc(o.product_name)+'</b></td>' +
      '<td>'+esc(o.plan)+'</td>' +
      '<td><b>₹'+(o.amount||0).toFixed(2)+'</b></td>' +
      '<td><span class="mono" style="font-size:10px">'+esc(o.api_key)+'</span></td>' +
      '<td style="font-size:11px">'+exp+'</td>' +
      '<td style="font-size:11px">'+(o.created_at||'').slice(0,16).replace('T',' ')+'</td>' +
    '</tr>';
  }).join('');
}

/* ========== RESELLERS ========== */
async function loadResellers(){
  const d = await jget('/admin/api/resellers');
  if(!d || !d.ok) return;
  const tb = $('#resellersBody');
  if(!d.resellers.length){ tb.innerHTML = '<tr><td colspan="6" class="empty">No resellers yet</td></tr>'; return; }
  tb.innerHTML = d.resellers.map(u => {
    const badge = u.reseller_status === 'approved' ? '<span class="badge b-active">APPROVED</span>' :
      u.reseller_status === 'pending' ? '<span class="badge b-pending">PENDING</span>' :
      '<span class="badge b-exp">REJECTED</span>';
    const actions = u.reseller_status === 'pending' ?
      '<div class="acts"><button class="btn green sm" data-act="approve" data-id="'+u.tg_id+'">APPROVE</button>' +
      '<button class="btn red sm" data-act="reject" data-id="'+u.tg_id+'">REJECT</button></div>' :
      '<span style="color:#7b93b5">—</span>';
    return '<tr>' +
      '<td><span class="mono">'+u.tg_id+'</span></td>' +
      '<td>'+(u.username ? '@'+esc(u.username) : 'N/A')+'</td>' +
      '<td><b>₹'+(u.wallet||0).toFixed(2)+'</b></td>' +
      '<td>'+badge+'</td>' +
      '<td style="font-size:11px">'+(u.created_at||'').slice(0,10)+'</td>' +
      '<td>'+actions+'</td>' +
    '</tr>';
  }).join('');
}
$('#resellersBody').addEventListener('click', async e => {
  const btn = e.target.closest('button[data-act]'); if(!btn) return;
  const r = await jsend('/admin/api/resellers/'+btn.dataset.id+'/'+btn.dataset.act, 'POST', {}, btn);
  toast(r&&r.ok?'Done':'Failed', r&&r.ok?'ok':'err');
  loadResellers();
});

/* ========== TUTORIALS ========== */
async function loadTutorials(){
  const d = await jget('/admin/api/tutorials');
  if(!d || !d.ok) return;
  const tb = $('#tutorialsBody');
  if(!d.tutorials.length){ tb.innerHTML = '<div class="empty">No tutorial videos uploaded yet. Send a video via Telegram bot from admin chat.</div>'; return; }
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

/* ========== LOGS ========== */
async function loadLogs(){
  const q = $('#logSearch').value.trim();
  const d = await jget('/admin/api/logs?q=' + encodeURIComponent(q));
  if(!d || !d.ok) return;
  const tb = $('#logsBody');
  if(!d.logs.length){ tb.innerHTML = '<tr><td colspan="6" class="empty">No logs yet</td></tr>'; return; }
  tb.innerHTML = d.logs.map(l => '<tr>' +
    '<td style="font-size:11px">'+(l.ts||'').slice(0,16).replace('T',' ')+'</td>' +
    '<td style="font-size:10px"><span class="mono">'+esc((l.key||'').slice(0,20))+'</span></td>' +
    '<td>'+esc(l.tool)+'</td>' +
    '<td style="font-size:10.5px;max-width:200px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">'+esc(l.query)+'</td>' +
    '<td style="font-size:10px">'+esc((l.ip||'').slice(0,20))+'</td>' +
    '<td>'+(l.status==='OK'?'<span class="badge b-active">OK</span>':'<span class="badge b-exp">'+esc(l.status)+'</span>')+'</td>' +
  '</tr>').join('');
}

/* ========== DOCS ========== */
async function renderDocs(){
  $('#baseUrl').textContent = location.origin + '/api';
  const d = await jget('/admin/api/tools');
  if(!d || !d.ok) return;
  $('#docsList').innerHTML = d.tools.map(t => '<div class="doc-item" style="padding:14px;border-radius:12px;background:rgba(2,8,16,.6);border:1px solid rgba(0,229,255,.1);margin-bottom:10px">' +
    '<div style="font-size:13px;font-weight:700">'+esc(t.label)+'</div>' +
    '<div class="mono" style="margin-top:6px;color:#8ce8ff">/api/'+esc(t.id)+'?key=YOUR_KEY&'+t.params.map(p=>p+'=...').join('&')+'</div>' +
  '</div>').join('');
}
function copyBaseUrl(){ copyText(location.origin + '/api'); }

/* ========== SETTINGS ========== */
async function loadSettings(){
  const d = await jget('/admin/api/telegram/config');
  if(!d || !d.ok) return;
  $('#tgToken').value = d.token || '';
  $('#tgChat').value = d.chat_id || '';
  $('#tgChannel').value = d.channel_id || '';
  $('#supportUser').value = d.support_username || '';
  $('#resellerPrice').value = d.reseller_price || 149;
  $('#publicUrl').value = d.public_url || '';
  $('#rpKeyId').value = d.razorpay_key_id || '';
  $('#rpKeySecret').value = '';
  $('#rpKeySecret').placeholder = d.razorpay_key_secret_set ? '●●●●● (saved)' : 'Your secret key';
  $('#maintToggle').checked = !!d.maintenance;
  $('#botStatus').textContent = d.bot_running ? '✅ Polling active' : '⏸ Not running';
  $('#tgTokenStatus').textContent = d.token ? ('✅ Token set (' + d.token.slice(-8) + ')' ) : 'Not configured';
}
async function saveTgToken(btn){
  const r = await jsend('/admin/api/telegram/save-token', 'POST', {token: $('#tgToken').value.trim()}, btn);
  if(r && r.ok){ toast('Bot connected as @' + r.bot_username); loadSettings(); }
  else toast(r && r.error || 'Failed', 'err');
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
async function saveRazorpay(btn){
  const r = await jsend('/admin/api/telegram/save-razorpay', 'POST', {
    key_id: $('#rpKeyId').value.trim(), key_secret: $('#rpKeySecret').value.trim()
  }, btn);
  if(r && r.ok){ toast('Razorpay keys saved'); $('#rpKeySecret').value = ''; loadSettings(); }
  else toast(r && r.error || 'Failed', 'err');
}
async function toggleMaintenance(){
  const enabled = $('#maintToggle').checked;
  const r = await jsend('/admin/api/telegram/maintenance', 'POST', {enabled: enabled});
  toast(r&&r.ok ? (enabled?'Maintenance ON':'Maintenance OFF') : 'Failed', r&&r.ok?'ok':'err');
}
async function installBot(btn){
  const r = await jsend('/admin/api/telegram/install', 'POST', {}, btn);
  if(r && r.ok){ toast('Bot started 24/7 ✅'); loadSettings(); }
  else toast(r && r.error || 'Failed', 'err');
}
async function testBot(btn){
  const r = await jsend('/admin/api/telegram/test', 'POST', {}, btn);
  toast(r&&r.ok?'Test sent ✅':'Test failed', r&&r.ok?'ok':'err');
}
async function showTgStatus(){
  const d = await jget('/admin/api/telegram/status');
  if(d && d.ok && d.configured){
    $('#botStatus').textContent = 'Polling: ' + (d.running?'✅ active':'⏸ stopped') + ' · ' + JSON.stringify(d.info.result||{}).slice(0,120);
  }
}

// Initial load
loadOverview();
</script>
</body></html>"""

# ----------------------------- START ----------------------------
if __name__ == "__main__":
    # Auto-start bot poller if token is configured
    if get_bot_token():
        start_bot_thread()
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
