import asyncio
import re
import os
import sys
import json
import sqlite3
import logging
import threading
import secrets
import socket
import time
from datetime import datetime, timedelta
from flask import Flask, request, jsonify
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes
from playwright.async_api import async_playwright
from bs4 import BeautifulSoup
from dotenv import load_dotenv

# ================= ENV =================
load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN", "8257092830:AAFAXHSaPPp9QCb9p1zC0NCtkY9Yt_c_EeI")
ADMIN_IDS = [int(id) for id in os.getenv("ADMIN_IDS", "8744359777").split(",")]
USERNAME = os.getenv("SMSHADI_USER", "instagram_work")
PASSWORD = os.getenv("SMSHADI_PASS", "instagram_work")
LOGIN_URL = os.getenv("LOGIN_URL", "http://smshadi.net/login")
STATS_URL = os.getenv("STATS_URL", "http://smshadi.net/agent/SMSCDRStats")

# ================= FOLDER & FILES =================
DATA_FOLDER = "HADI_SMS_DATA"
os.makedirs(DATA_FOLDER, exist_ok=True)
COOKIE_FILE = os.path.join(DATA_FOLDER, "cookies.json")
DB_FILE = os.path.join(DATA_FOLDER, "otp.db")
JSON_FILE = os.path.join(DATA_FOLDER, "otp_log.json")

# ================= LOGGING =================
logging.basicConfig(
    format="%(asctime)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ================= CONFIG =================
API_PORT = int(os.getenv("API_PORT", 8976))
API_HOST = os.getenv("API_HOST", "127.0.0.1")
REFRESH_INTERVAL = int(os.getenv("REFRESH_INTERVAL", 5))
HEADLESS = os.getenv("HEADLESS", "False").lower() == "true"  # False রাখুন দেখার জন্য
SLOW_MO = int(os.getenv("SLOW_MO", 500))  # 500ms ধীরে ধীরে চলবে, দেখতে সুবিধা
RESTART_TIMEOUT = int(os.getenv("RESTART_TIMEOUT", 120))
RESTART_COOLDOWN = 300

# ================= MOBILE VIEWPORT =================
VIEWPORT = {
    'width': int(os.getenv("VIEWPORT_WIDTH", 375)),   # iPhone SE/12 সাইজ
    'height': int(os.getenv("VIEWPORT_HEIGHT", 812))
}
DEVICE_SCALE = float(os.getenv("DEVICE_SCALE", 2.0))  # Retina ডিসপ্লের জন্য

# ================= COUNTRY MAP =================
COUNTRY_CODE_MAP = {
    "1": ("US", "🇺🇸", "USA"),
    "7": ("RU", "🇷🇺", "RUSSIA"),
    "20": ("EG", "🇪🇬", "EGYPT"),
    "27": ("ZA", "🇿🇦", "SOUTH AFRICA"),
    "30": ("GR", "🇬🇷", "GREECE"),
    "31": ("NL", "🇳🇱", "NETHERLANDS"),
    "33": ("FR", "🇫🇷", "FRANCE"),
    "34": ("ES", "🇪🇸", "SPAIN"),
    "39": ("IT", "🇮🇹", "ITALY"),
    "40": ("RO", "🇷🇴", "ROMANIA"),
    "41": ("CH", "🇨🇭", "SWITZERLAND"),
    "43": ("AT", "🇦🇹", "AUSTRIA"),
    "44": ("GB", "🇬🇧", "UNITED KINGDOM"),
    "46": ("SE", "🇸🇪", "SWEDEN"),
    "48": ("PL", "🇵🇱", "POLAND"),
    "49": ("DE", "🇩🇪", "GERMANY"),
    "51": ("PE", "🇵🇪", "PERU"),
    "52": ("MX", "🇲🇽", "MEXICO"),
    "54": ("AR", "🇦🇷", "ARGENTINA"),
    "55": ("BR", "🇧🇷", "BRAZIL"),
    "56": ("CL", "🇨🇱", "CHILE"),
    "57": ("CO", "🇨🇴", "COLOMBIA"),
    "58": ("VE", "🇻🇪", "VENEZUELA"),
    "60": ("MY", "🇲🇾", "MALAYSIA"),
    "62": ("ID", "🇮🇩", "INDONESIA"),
    "63": ("PH", "🇵🇭", "PHILIPPINES"),
    "66": ("TH", "🇹🇭", "THAILAND"),
    "81": ("JP", "🇯🇵", "JAPAN"),
    "82": ("KR", "🇰🇷", "SOUTH KOREA"),
    "84": ("VN", "🇻🇳", "VIETNAM"),
    "86": ("CN", "🇨🇳", "CHINA"),
    "90": ("TR", "🇹🇷", "TURKEY"),
    "91": ("IN", "🇮🇳", "INDIA"),
    "92": ("PK", "🇵🇰", "PAKISTAN"),
    "93": ("AF", "🇦🇫", "AFGHANISTAN"),
    "94": ("LK", "🇱🇰", "SRI LANKA"),
    "95": ("MM", "🇲🇲", "MYANMAR"),
    "98": ("IR", "🇮🇷", "IRAN"),
    "211": ("SS", "🇸🇸", "SOUTH SUDAN"),
    "212": ("MA", "🇲🇦", "MOROCCO"),
    "213": ("DZ", "🇩🇿", "ALGERIA"),
    "216": ("TN", "🇹🇳", "TUNISIA"),
    "218": ("LY", "🇱🇾", "LIBYA"),
    "220": ("GM", "🇬🇲", "GAMBIA"),
    "221": ("SN", "🇸🇳", "SENEGAL"),
    "222": ("MR", "🇲🇷", "MAURITANIA"),
    "223": ("ML", "🇲🇱", "MALI"),
    "224": ("GN", "🇬🇳", "GUINEA"),
    "225": ("CI", "🇨🇮", "IVORY COAST"),
    "226": ("BF", "🇧🇫", "BURKINA FASO"),
    "227": ("NE", "🇳🇪", "NIGER"),
    "228": ("TG", "🇹🇬", "TOGO"),
    "229": ("BJ", "🇧🇯", "BENIN"),
    "230": ("MU", "🇲🇺", "MAURITIUS"),
    "231": ("LR", "🇱🇷", "LIBERIA"),
    "232": ("SL", "🇸🇱", "SIERRA LEONE"),
    "233": ("GH", "🇬🇭", "GHANA"),
    "234": ("NG", "🇳🇬", "NIGERIA"),
    "235": ("TD", "🇹🇩", "CHAD"),
    "236": ("CF", "🇨🇫", "CENTRAL AFRICAN REPUBLIC"),
    "237": ("CM", "🇨🇲", "CAMEROON"),
    "238": ("CV", "🇨🇻", "CAPE VERDE"),
    "239": ("ST", "🇸🇹", "SAO TOME AND PRINCIPE"),
    "240": ("GQ", "🇬🇶", "EQUATORIAL GUINEA"),
    "241": ("GA", "🇬🇦", "GABON"),
    "242": ("CG", "🇨🇬", "CONGO"),
    "243": ("CD", "🇨🇩", "DR CONGO"),
    "244": ("AO", "🇦🇴", "ANGOLA"),
    "245": ("GW", "🇬🇼", "GUINEA-BISSAU"),
    "246": ("IO", "🇮🇴", "BRITISH INDIAN OCEAN TERRITORY"),
    "248": ("SC", "🇸🇨", "SEYCHELLES"),
    "249": ("SD", "🇸🇩", "SUDAN"),
    "250": ("RW", "🇷🇼", "RWANDA"),
    "251": ("ET", "🇪🇹", "ETHIOPIA"),
    "252": ("SO", "🇸🇴", "SOMALIA"),
    "253": ("DJ", "🇩🇯", "DJIBOUTI"),
    "254": ("KE", "🇰🇪", "KENYA"),
    "255": ("TZ", "🇹🇿", "TANZANIA"),
    "256": ("UG", "🇺🇬", "UGANDA"),
    "257": ("BI", "🇧🇮", "BURUNDI"),
    "258": ("MZ", "🇲🇿", "MOZAMBIQUE"),
    "260": ("ZM", "🇿🇲", "ZAMBIA"),
    "261": ("MG", "🇲🇬", "MADAGASCAR"),
    "262": ("RE", "🇷🇪", "REUNION"),
    "263": ("ZW", "🇿🇼", "ZIMBABWE"),
    "264": ("NA", "🇳🇦", "NAMIBIA"),
    "265": ("MW", "🇲🇼", "MALAWI"),
    "266": ("LS", "🇱🇸", "LESOTHO"),
    "267": ("BW", "🇧🇼", "BOTSWANA"),
    "268": ("SZ", "🇸🇿", "ESWATINI"),
    "269": ("KM", "🇰🇲", "COMOROS"),
    "290": ("SH", "🇸🇭", "SAINT HELENA"),
    "291": ("ER", "🇪🇷", "ERITREA"),
    "297": ("AW", "🇦🇼", "ARUBA"),
    "298": ("FO", "🇫🇴", "FAROE ISLANDS"),
    "299": ("GL", "🇬🇱", "GREENLAND"),
    "350": ("GI", "🇬🇮", "GIBRALTAR"),
    "351": ("PT", "🇵🇹", "PORTUGAL"),
    "352": ("LU", "🇱🇺", "LUXEMBOURG"),
    "353": ("IE", "🇮🇪", "IRELAND"),
    "354": ("IS", "🇮🇸", "ICELAND"),
    "355": ("AL", "🇦🇱", "ALBANIA"),
    "356": ("MT", "🇲🇹", "MALTA"),
    "357": ("CY", "🇨🇾", "CYPRUS"),
    "358": ("FI", "🇫🇮", "FINLAND"),
    "359": ("BG", "🇧🇬", "BULGARIA"),
    "370": ("LT", "🇱🇹", "LITHUANIA"),
    "371": ("LV", "🇱🇻", "LATVIA"),
    "372": ("EE", "🇪🇪", "ESTONIA"),
    "373": ("MD", "🇲🇩", "MOLDOVA"),
    "374": ("AM", "🇦🇲", "ARMENIA"),
    "375": ("BY", "🇧🇾", "BELARUS"),
    "376": ("AD", "🇦🇩", "ANDORRA"),
    "377": ("MC", "🇲🇨", "MONACO"),
    "378": ("SM", "🇸🇲", "SAN MARINO"),
    "380": ("UA", "🇺🇦", "UKRAINE"),
    "381": ("RS", "🇷🇸", "SERBIA"),
    "382": ("ME", "🇲🇪", "MONTENEGRO"),
    "383": ("XK", "🇽🇰", "KOSOVO"),
    "385": ("HR", "🇭🇷", "CROATIA"),
    "386": ("SI", "🇸🇮", "SLOVENIA"),
    "387": ("BA", "🇧🇦", "BOSNIA AND HERZEGOVINA"),
    "389": ("MK", "🇲🇰", "NORTH MACEDONIA"),
    "420": ("CZ", "🇨🇿", "CZECH REPUBLIC"),
    "421": ("SK", "🇸🇰", "SLOVAKIA"),
    "423": ("LI", "🇱🇮", "LIECHTENSTEIN"),
    "500": ("FK", "🇫🇰", "FALKLAND ISLANDS"),
    "501": ("BZ", "🇧🇿", "BELIZE"),
    "502": ("GT", "🇬🇹", "GUATEMALA"),
    "503": ("SV", "🇸🇻", "EL SALVADOR"),
    "504": ("HN", "🇭🇳", "HONDURAS"),
    "505": ("NI", "🇳🇮", "NICARAGUA"),
    "506": ("CR", "🇨🇷", "COSTA RICA"),
    "507": ("PA", "🇵🇦", "PANAMA"),
    "509": ("HT", "🇭🇹", "HAITI"),
    "590": ("GP", "🇬🇵", "GUADELOUPE"),
    "591": ("BO", "🇧🇴", "BOLIVIA"),
    "592": ("GY", "🇬🇾", "GUYANA"),
    "593": ("EC", "🇪🇨", "ECUADOR"),
    "594": ("GF", "🇬🇫", "FRENCH GUIANA"),
    "595": ("PY", "🇵🇾", "PARAGUAY"),
    "596": ("MQ", "🇲🇶", "MARTINIQUE"),
    "597": ("SR", "🇸🇷", "SURINAME"),
    "598": ("UY", "🇺🇾", "URUGUAY"),
    "599": ("BQ", "🇧🇶", "CARIBBEAN NETHERLANDS"),
    "880": ("BD", "🇧🇩", "BANGLADESH"),
    "960": ("MV", "🇲🇻", "MALDIVES"),
    "961": ("LB", "🇱🇧", "LEBANON"),
    "962": ("JO", "🇯🇴", "JORDAN"),
    "963": ("SY", "🇸🇾", "SYRIA"),
    "964": ("IQ", "🇮🇶", "IRAQ"),
    "965": ("KW", "🇰🇼", "KUWAIT"),
    "966": ("SA", "🇸🇦", "SAUDI ARABIA"),
    "967": ("YE", "🇾🇪", "YEMEN"),
    "968": ("OM", "🇴🇲", "OMAN"),
    "970": ("PS", "🇵🇸", "PALESTINE"),
    "971": ("AE", "🇦🇪", "UAE"),
    "972": ("IL", "🇮🇱", "ISRAEL"),
    "973": ("BH", "🇧🇭", "BAHRAIN"),
    "974": ("QA", "🇶🇦", "QATAR"),
    "975": ("BT", "🇧🇹", "BHUTAN"),
    "976": ("MN", "🇲🇳", "MONGOLIA"),
    "977": ("NP", "🇳🇵", "NEPAL"),
    "992": ("TJ", "🇹🇯", "TAJIKISTAN"),
    "993": ("TM", "🇹🇲", "TURKMENISTAN"),
    "994": ("AZ", "🇦🇿", "AZERBAIJAN"),
    "995": ("GE", "🇬🇪", "GEORGIA"),
    "996": ("KG", "🇰🇬", "KYRGYZSTAN"),
    "998": ("UZ", "🇺🇿", "UZBEKISTAN"),
}

ISO_TO_INFO = {}
for code, val in COUNTRY_CODE_MAP.items():
    if len(val) >= 3:
        iso, flag, name = val[0], val[1], val[2]
        ISO_TO_INFO[iso] = (flag, name)

NAME_TO_ISO = {}
for code, val in COUNTRY_CODE_MAP.items():
    if len(val) >= 3:
        iso = val[0]
        name = val[2].lower()
        NAME_TO_ISO[name] = iso
        if name == "united kingdom":
            NAME_TO_ISO["uk"] = "GB"
            NAME_TO_ISO["gb"] = "GB"
        elif name == "united states":
            NAME_TO_ISO["us"] = "US"
        elif name == "united arab emirates":
            NAME_TO_ISO["uae"] = "AE"
        elif name == "south korea":
            NAME_TO_ISO["kr"] = "KR"

def get_country_code(country_name):
    if not country_name:
        return ""
    lower = country_name.lower()
    if lower in NAME_TO_ISO:
        return NAME_TO_ISO[lower]
    clean = re.sub(r'[^a-zA-Z]', '', lower)
    for key in NAME_TO_ISO:
        if clean in key or key in clean:
            return NAME_TO_ISO[key]
    return ""

# ================= DATABASE =================
def get_db():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS messages (
        id TEXT PRIMARY KEY,
        number TEXT,
        otp TEXT,
        service TEXT,
        country TEXT,
        country_code TEXT,
        timestamp TEXT,
        full_message TEXT
    )''')
    c.execute("PRAGMA table_info(messages)")
    columns = [col[1] for col in c.fetchall()]
    if "full_message" not in columns:
        c.execute("ALTER TABLE messages ADD COLUMN full_message TEXT")
    if "country_code" not in columns:
        c.execute("ALTER TABLE messages ADD COLUMN country_code TEXT")

    c.execute('''CREATE TABLE IF NOT EXISTS api_tokens (
        token TEXT PRIMARY KEY,
        name TEXT,
        created_by INTEGER,
        created_at TEXT,
        expires_at TEXT,
        is_active INTEGER DEFAULT 1
    )''')
    conn.commit()
    c.execute("SELECT token FROM api_tokens WHERE token='test_token_123'")
    if not c.fetchone():
        expiry = (datetime.now() + timedelta(days=30)).strftime("%Y-%m-%d %H:%M:%S")
        c.execute(
            "INSERT INTO api_tokens (token, name, created_by, created_at, expires_at, is_active) VALUES (?,?,?,?,?,1)",
            ("test_token_123", "TestToken", ADMIN_IDS[0], datetime.now().strftime("%Y-%m-%d %H:%M:%S"), expiry)
        )
        logger.info("🔑 Test token created.")
    conn.commit()
    conn.close()

def is_duplicate(msg_id):
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT id FROM messages WHERE id=?", (msg_id,))
    exists = c.fetchone() is not None
    conn.close()
    return exists

def save_message(msg_id, number, otp, service, country, country_code, timestamp, full_message):
    conn = get_db()
    c = conn.cursor()
    c.execute(
        """INSERT OR IGNORE INTO messages 
           (id, number, otp, service, country, country_code, timestamp, full_message) 
           VALUES (?,?,?,?,?,?,?,?)""",
        (msg_id, number, otp, service, country, country_code, timestamp, full_message)
    )
    conn.commit()
    conn.close()

def get_otps_by_number(number, limit=50):
    conn = get_db()
    c = conn.cursor()
    c.execute(
        "SELECT otp, timestamp, service, country, country_code, full_message FROM messages WHERE number=? ORDER BY timestamp DESC LIMIT ?",
        (number, limit)
    )
    rows = c.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def get_all_otps(limit=50):
    conn = get_db()
    c = conn.cursor()
    c.execute(
        "SELECT number, otp, service, country, country_code, timestamp, full_message FROM messages ORDER BY timestamp DESC LIMIT ?",
        (limit,)
    )
    rows = c.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def get_otp_count():
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM messages")
    return c.fetchone()[0]

def get_token_info(token):
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM api_tokens WHERE token=?", (token,))
    row = c.fetchone()
    conn.close()
    return dict(row) if row else None

def create_token(name, days=30):
    token = secrets.token_hex(16)
    created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    expires_at = (datetime.now() + timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
    conn = get_db()
    c = conn.cursor()
    c.execute(
        "INSERT INTO api_tokens (token, name, created_by, created_at, expires_at, is_active) VALUES (?,?,?,?,?,1)",
        (token, name, ADMIN_IDS[0], created_at, expires_at)
    )
    conn.commit()
    conn.close()
    return token, created_at, expires_at

def create_token_with_date(name, expiry_date):
    token = secrets.token_hex(16)
    created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = get_db()
    c = conn.cursor()
    c.execute(
        "INSERT INTO api_tokens (token, name, created_by, created_at, expires_at, is_active) VALUES (?,?,?,?,?,1)",
        (token, name, ADMIN_IDS[0], created_at, expiry_date)
    )
    conn.commit()
    conn.close()
    return token, created_at, expiry_date

def deactivate_token(token):
    conn = get_db()
    c = conn.cursor()
    c.execute("UPDATE api_tokens SET is_active=0 WHERE token=?", (token,))
    conn.commit()
    conn.close()

def activate_token(token):
    conn = get_db()
    c = conn.cursor()
    c.execute("UPDATE api_tokens SET is_active=1 WHERE token=?", (token,))
    conn.commit()
    conn.close()

def get_all_tokens():
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM api_tokens ORDER BY created_at DESC")
    return [dict(row) for row in c.fetchall()]

def get_token_count():
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM api_tokens")
    return c.fetchone()[0]

def get_active_count():
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM api_tokens WHERE is_active=1 AND expires_at > datetime('now')")
    return c.fetchone()[0]

def get_inactive_count():
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM api_tokens WHERE is_active=0 OR expires_at <= datetime('now')")
    return c.fetchone()[0]

# ================= JSON LOG =================
def append_to_json_log(entry):
    try:
        if os.path.exists(JSON_FILE):
            with open(JSON_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
        else:
            data = []
        if not isinstance(data, list):
            data = []
        data.append(entry)
        with open(JSON_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except Exception as e:
        logger.error(f"❌ JSON write failed: {e}")

# ================= OTP EXTRACTION =================
def extract_otp_from_sms(sms_text):
    if not sms_text:
        return None
    text = ' '.join(sms_text.split())
    
    patterns = [
        (r'#(\d{4,8})\b', None),
        (r'(?:code|otp|pin|verification|auth|security code|one[- ]time|password)\s*(?:is\s*)?[:;.]?\s*#?\s*(\d{4,8})', None),
        (r'\b(\d{4,8})\b', None),
        (r'(\d{3})[-—\s](\d{3})', 6),
        (r'(\d{2})[-—\s](\d{3})', 5),
        (r'(\d{3})[-—\s](\d{2})', 5),
        (r'(\d{3})[-—\s](\d{2})[-—\s](\d{2})', 7),
        (r'(\d{4})[-—\s](\d{4})', 8),
        (r'[\(\[]\s*(\d{4,8})\s*[\)\]]', None),
    ]
    
    for pattern, expected_len in patterns:
        match = re.search(pattern, text, re.I)
        if match:
            if expected_len:
                digits = ''.join(match.groups())
                if len(digits) == expected_len and digits.isdigit():
                    return digits
            else:
                if len(match.groups()) > 1:
                    digits = ''.join(match.groups())
                    if digits.isdigit():
                        return digits
                else:
                    digits = match.group(1) if match.groups() else match.group(0)
                    if digits.isdigit():
                        return digits
    return None

def detect_service_from_sms(msg):
    if not msg:
        return "UNKNOWN"
    msg_l = msg.lower()
    patterns = {
        "WhatsApp": [r'whatsapp'],
        "Telegram": [r'telegram'],
        "Facebook": [r'facebook', r'fb'],
        "Instagram": [r'instagram', r'ig'],
        "Google": [r'google', r'gmail'],
        "Amazon": [r'amazon'],
        "Uber": [r'uber'],
        "Bolt": [r'bolt'],
        "PayPal": [r'paypal'],
        "Binance": [r'binance'],
        "Netflix": [r'netflix'],
        "Amex": [r'amex'],
        "KUICK": [r'kuick'],
        "Telkom": [r'telkom'],
        "ISM": [r'ism'],
        "Casushi": [r'casushi'],
        "Razer": [r'razer'],
        "Qsms": [r'qsms'],
        "RedotPay": [r'redotpay'],
    }
    for srv, pats in patterns.items():
        for p in pats:
            if re.search(p, msg_l):
                return srv
    return "UNKNOWN"

# ================= WATCHDOG =================
last_success_time = datetime.now()
last_restart_time = datetime.now() - timedelta(seconds=RESTART_COOLDOWN)

def restart_script():
    global last_restart_time
    now = datetime.now()
    if (now - last_restart_time).total_seconds() < RESTART_COOLDOWN:
        logger.warning(f"⏳ Restart cooldown active, skipping restart.")
        return
    last_restart_time = now
    logger.info("🔄 Script restarting (inactivity detected)...")
    python = sys.executable
    os.execl(python, python, *sys.argv)

async def watchdog_task():
    global last_success_time
    while True:
        await asyncio.sleep(10)
        if (datetime.now() - last_success_time).total_seconds() > RESTART_TIMEOUT:
            logger.error(f"❌ No activity for {RESTART_TIMEOUT} seconds! Restarting...")
            restart_script()

# ================= STEP-BY-STEP VISUAL LOGGING =================
async def log_step(message, emoji="▶️"):
    """প্রতিটি স্টেপ কনসোলে ও ব্রাউজারে দেখান"""
    logger.info(f"{emoji} {message}")
    try:
        # ব্রাউজারের কনসোলে মেসেজ দেখান (যদি page থাকে)
        if page:
            await page.evaluate(f"console.log('🟢 {message}')")
    except:
        pass

# ================= LOGIN & STAY ON STATS PAGE =================
async def login_and_go_to_stats(playwright):
    global last_success_time, page, context, browser
    
    logger.info("=" * 60)
    logger.info("🚀 STARTING BROWSER WITH MOBILE VIEWPORT")
    logger.info(f"📱 Viewport: {VIEWPORT['width']}x{VIEWPORT['height']}")
    logger.info("=" * 60)
    
    browser = await playwright.chromium.launch(
        headless=HEADLESS,
        slow_mo=SLOW_MO,
        args=[
            "--disable-blink-features=AutomationControlled",
            "--no-sandbox",
            "--disable-setuid-sandbox",
            "--disable-dev-shm-usage",
            "--disable-web-security",  # CORS issues এড়াতে
            "--disable-features=IsolateOrigins,site-per-process",
        ]
    )
    
    # মোবাইল ভিউপোর্ট সহ কনটেক্সট
    context = await browser.new_context(
        viewport=VIEWPORT,
        device_scale_factor=DEVICE_SCALE,
        user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1"
    )
    page = await context.new_page()
    
    # লাইভ কনসোল লগ ক্যাপচার করুন
    page.on("console", lambda msg: logger.info(f"🌐 Browser Console: {msg.text}"))
    page.on("pageerror", lambda err: logger.error(f"❌ Page Error: {err}"))

    try:
        # STEP 1: লগইন পেজে যান
        await log_step("Navigating to login page...", "🌐")
        await page.goto(LOGIN_URL, wait_until="domcontentloaded", timeout=30000)
        await page.screenshot(path=os.path.join(DATA_FOLDER, "01_login_page.png"))
        logger.info("✅ Login page loaded! Screenshot saved: 01_login_page.png")
        
        # STEP 2: ইউজারনেম ও পাসওয়ার্ড
        await log_step("Filling username and password...", "✍️")
        await page.fill("input[name='username']", USERNAME)
        await page.fill("input[name='password']", PASSWORD)
        await page.screenshot(path=os.path.join(DATA_FOLDER, "02_credentials_filled.png"))
        logger.info("✅ Credentials filled! Screenshot: 02_credentials_filled.png")

        # STEP 3: ক্যাপচা
        await log_step("Looking for captcha...", "🧩")
        body = await page.inner_text("body")
        match = re.search(r"(\d+)\s*\+\s*(\d+)\s*=\s*\?", body)
        if match:
            answer = int(match.group(1)) + int(match.group(2))
            logger.info(f"✅ Captcha: {match.group(1)} + {match.group(2)} = {answer}")
            await page.fill("input[name='capt']", str(answer))
            await page.screenshot(path=os.path.join(DATA_FOLDER, "03_captcha_filled.png"))
            logger.info("✅ Captcha filled! Screenshot: 03_captcha_filled.png")
        else:
            logger.warning("⚠️ Captcha not found! Taking screenshot...")
            await page.screenshot(path=os.path.join(DATA_FOLDER, "03_captcha_not_found.png"))

        # STEP 4: লগইন বাটন ক্লিক
        await log_step("Clicking login button...", "🚀")
        async with page.expect_navigation(wait_until="networkidle", timeout=30000):
            await page.click("button.login100-form-btn")
        
        current_url = page.url
        logger.info(f"📍 After login, URL: {current_url}")
        await page.screenshot(path=os.path.join(DATA_FOLDER, "04_after_login.png"))
        logger.info("✅ Screenshot: 04_after_login.png")
        
        if "login" in current_url.lower():
            logger.error("❌ Still on login page after click!")
            await browser.close()
            return False

        # STEP 5: হোমপেজ ভিজিট (সেশন অ্যাক্টিভেট)
        await log_step("Visiting homepage to activate session...", "🏠")
        await page.goto("http://smshadi.net/", wait_until="domcontentloaded", timeout=20000)
        await page.screenshot(path=os.path.join(DATA_FOLDER, "05_homepage.png"))
        logger.info("✅ Homepage loaded! Screenshot: 05_homepage.png")
        
        try:
            await page.wait_for_selector("text=Dashboard, text=Welcome, text=SMSCDR", timeout=8000)
            logger.info("✅ Dashboard/Homepage loaded. Session activated!")
        except:
            logger.warning("⚠️ Dashboard element not found, but continuing...")
        
        await page.wait_for_timeout(2000)

        # STEP 6: স্ট্যাটস পেজে যান
        await log_step("Navigating to stats page...", "📊")
        await page.goto(STATS_URL, wait_until="networkidle", timeout=30000)
        await page.screenshot(path=os.path.join(DATA_FOLDER, "06_stats_page.png"))
        logger.info("✅ Stats page loaded! Screenshot: 06_stats_page.png")

        if "login" in page.url.lower():
            logger.error("❌ Redirected to login after visiting stats!")
            await browser.close()
            return False

        # STEP 7: টেবিল চেক
        await log_step("Checking for stats table...", "🔍")
        try:
            await page.wait_for_selector("table#dt, table.data-tbl-boxy, table", timeout=10000)
            logger.info("✅ Stats table found!")
            await page.screenshot(path=os.path.join(DATA_FOLDER, "07_table_found.png"))
        except:
            logger.warning("⚠️ Stats table not found, but proceeding.")
            await page.screenshot(path=os.path.join(DATA_FOLDER, "07_table_not_found.png"))

        # STEP 8: কুকি সেভ
        await log_step("Saving cookies...", "🍪")
        await context.storage_state(path=COOKIE_FILE)
        logger.info(f"🍪 Cookies saved to {COOKIE_FILE}")

        # STEP 9: শো রিপোর্ট ক্লিক
        await log_step("Clicking Show Report button...", "🖱️")
        try:
            show_btn = await page.query_selector("input#sbutton[data='2']")
            if not show_btn:
                show_btn = await page.query_selector("input[type='submit'][value='Show Report']")
            if show_btn:
                await show_btn.click()
                logger.info("✅ Initial Show Report clicked")
                await page.wait_for_timeout(3000)
                await page.screenshot(path=os.path.join(DATA_FOLDER, "08_show_report.png"))
            else:
                logger.warning("⚠️ Show Report button not found")
        except Exception as e:
            logger.warning(f"⚠️ Initial Show Report error: {e}")

        last_success_time = datetime.now()
        logger.info("=" * 60)
        logger.info("✅ ALL STEPS COMPLETED SUCCESSFULLY!")
        logger.info("📱 Browser is now on SMSCDRStats page (mobile view)")
        logger.info("🔄 Will keep refreshing every 5 seconds")
        logger.info("=" * 60)
        return True

    except Exception as e:
        logger.error(f"❌ Login/Setup error: {e}")
        try:
            await page.screenshot(path=os.path.join(DATA_FOLDER, "error_screenshot.png"))
            logger.info("📸 Error screenshot saved: error_screenshot.png")
        except:
            pass
        try:
            await browser.close()
        except:
            pass
        return False

# ================= CLICK SHOW REPORT & GET OTP =================
async def click_show_report_and_get_otp():
    global last_success_time, page
    
    if page is None:
        logger.error("❌ Page not initialized!")
        return False, None

    try:
        cycle_start = time.time()
        
        # Click Show Report
        show_btn = await page.query_selector("input#sbutton[data='2']")
        if not show_btn:
            show_btn = await page.query_selector("input[type='submit'][value='Show Report']")
        
        if show_btn:
            await show_btn.click()
            await page.wait_for_timeout(3000)
        else:
            logger.warning("⚠️ Show Report button not found")
            return False, None

        # Get HTML
        html = await page.content()
        soup = BeautifulSoup(html, 'html.parser')

        # Find table
        table = soup.select_one('table#dt')
        if not table:
            table = soup.select_one('table.data-tbl-boxy')
        if not table:
            table = soup.find('table')
        if not table:
            logger.warning("⚠️ No table found")
            return False, None

        tbody = table.find('tbody')
        if not tbody:
            logger.warning("⚠️ No tbody found")
            return False, None

        rows = tbody.find_all('tr')
        if rows and len(rows) > 0:
            rows = rows[:-1]

        total_rows = len(rows)
        if total_rows > 0:
            logger.info(f"📊 Found {total_rows} data rows")
        else:
            logger.info("ℹ️ No data rows")

        results = []
        otp_count = 0

        for row in rows:
            cols = row.find_all('td')
            if len(cols) < 5:
                continue
            
            first_text = cols[0].get_text(strip=True)
            if not first_text or "Total" in first_text:
                continue

            try:
                date = cols[0].get_text(strip=True)
                range_val = cols[1].get_text(strip=True) if len(cols) > 1 else ""
                number = cols[2].get_text(strip=True) if len(cols) > 2 else ""
                cli = cols[3].get_text(strip=True) if len(cols) > 3 else ""
                sms = cols[4].get_text(strip=True) if len(cols) > 4 else ""

                if not number or not sms:
                    continue

                otp = extract_otp_from_sms(sms)
                if not otp:
                    continue

                otp_count += 1
                service = cli.strip() if cli and cli.strip() and cli.upper() not in ["UNKNOWN", "SERVICE", ""] else detect_service_from_sms(sms)
                country = range_val if range_val else "Unknown"
                country_code = get_country_code(country)

                msg_id = f"{date}_{number}_{otp}"
                results.append({
                    "id": msg_id,
                    "date": date,
                    "country": country,
                    "country_code": country_code,
                    "number": number,
                    "service": service,
                    "sms": sms,
                    "otp": otp
                })
            except Exception as e:
                logger.error(f"⚠️ Row error: {e}")
                continue

        if otp_count > 0:
            logger.info(f"✅ Found {otp_count} OTPs in this cycle")
            
            # লাইভ দেখানোর জন্য OTP পাওয়া গেলে স্ক্রিনশট
            await page.screenshot(path=os.path.join(DATA_FOLDER, f"otp_found_{datetime.now().strftime('%H%M%S')}.png"))
            
        cycle_time = time.time() - cycle_start
        logger.info(f"⏱️ Cycle completed in {cycle_time:.2f}s")
        
        last_success_time = datetime.now()
        return True, results

    except Exception as e:
        logger.error(f"❌ Stats error: {e}")
        try:
            current_url = page.url
            if "login" in current_url.lower():
                logger.warning("⚠️ Redirected to login - cookie expired")
                return "login_required", None
        except:
            pass
        return False, None

# ================= MONITOR LOOP =================
async def monitor_loop():
    global last_success_time, page, browser, context
    
    playwright = await async_playwright().start()

    login_attempts = 0
    while True:
        login_attempts += 1
        logger.info(f"🔑 Login attempt #{login_attempts}...")
        success = await login_and_go_to_stats(playwright)
        if success:
            logger.info("✅ Login successful! Now monitoring...")
            last_success_time = datetime.now()
            break
        else:
            logger.error(f"❌ Login attempt {login_attempts} failed")
            if login_attempts >= 5:
                logger.critical("❌ Too many login failures. Exiting.")
                return
            await asyncio.sleep(10)

    consecutive_failures = 0
    cycle_count = 0

    while True:
        try:
            cycle_count += 1
            logger.info(f"🔄 Monitor cycle #{cycle_count}")
            
            result, data = await click_show_report_and_get_otp()

            if result == "login_required":
                logger.warning("⚠️ Login required! Re-logging...")
                if os.path.exists(COOKIE_FILE):
                    os.remove(COOKIE_FILE)
                if browser:
                    await browser.close()
                success = await login_and_go_to_stats(playwright)
                if success:
                    logger.info("✅ Re-login successful!")
                    last_success_time = datetime.now()
                    consecutive_failures = 0
                else:
                    logger.error("❌ Re-login failed")
                await asyncio.sleep(REFRESH_INTERVAL)
                continue

            if result == True:
                consecutive_failures = 0
                last_success_time = datetime.now()
                if data and len(data) > 0:
                    new_count = 0
                    for entry in data:
                        if is_duplicate(entry["id"]):
                            continue
                        save_message(
                            entry["id"],
                            entry["number"],
                            entry["otp"],
                            entry["service"],
                            entry["country"],
                            entry.get("country_code", ""),
                            entry["date"],
                            entry["sms"]
                        )
                        append_to_json_log({
                            "id": entry["id"],
                            "number": entry["number"],
                            "otp": entry["otp"],
                            "service": entry["service"],
                            "country": entry["country"],
                            "country_code": entry.get("country_code", ""),
                            "timestamp": entry["date"],
                            "full_message": entry["sms"]
                        })
                        new_count += 1
                        logger.info(f"💾 NEW OTP: {entry['otp']} for {entry['number']} (Service: {entry['service']})")
                    if new_count:
                        logger.info(f"📤 Stored {new_count} new OTPs")
                else:
                    logger.info("🔄 No OTPs found in this cycle")
            else:
                consecutive_failures += 1
                logger.warning(f"⚠️ Click failed ({consecutive_failures})")
                if consecutive_failures >= 3:
                    logger.info("🔄 Attempting to reload page...")
                    try:
                        await page.reload()
                        await page.wait_for_timeout(3000)
                        consecutive_failures = 0
                    except Exception as e:
                        logger.error(f"❌ Reload failed: {e}")

            await asyncio.sleep(REFRESH_INTERVAL)

        except Exception as e:
            logger.error(f"❌ Monitor error: {e}")
            await asyncio.sleep(REFRESH_INTERVAL)

# ================= API SERVER =================
api_app = Flask(__name__)

@api_app.route('/ping', methods=['GET'])
def ping():
    return jsonify({"status": "ok", "message": "API is running!"})

@api_app.route('/all_otp', methods=['GET'])
def all_otp_api():
    token = request.args.get('token')
    if not token:
        return jsonify({"status": "error", "error": "missing_token", "message": "Token required"}), 400
    info = get_token_info(token)
    if not info or info["is_active"] != 1 or info["expires_at"] < datetime.now().strftime("%Y-%m-%d %H:%M:%S"):
        return jsonify({"status": "error", "error": "invalid_token", "message": "Invalid or expired token"}), 401
    try:
        rows = get_all_otps(50)
        if not rows:
            return jsonify({"status": "success", "Sms": "No OTPs found", "data": {"total": 0, "otps": []}})
        formatted = []
        for row in rows:
            formatted.append({
                "number": row.get("number", ""),
                "otp": row.get("otp", ""),
                "timestamp": row.get("timestamp", ""),
                "service": row.get("service", "UNKNOWN"),
                "country": row.get("country", "Unknown"),
                "country_code": row.get("country_code", ""),
                "message": row.get("full_message", "")
            })
        return jsonify({
            "status": "success",
            "Sms": f"Found {len(formatted)} recent OTPs",
            "data": {"total": len(formatted), "otps": formatted}
        })
    except Exception as e:
        logger.error(f"❌ Error in /all_otp: {e}")
        return jsonify({"status": "error", "error": "internal_error", "message": str(e)}), 500

@api_app.route('/get_otp', methods=['GET'])
def get_otp_api():
    token = request.args.get('token')
    number = request.args.get('number')
    if not token or not number:
        return jsonify({"status": "error", "message": "Token and number required"}), 400
    info = get_token_info(token)
    if not info or info["is_active"] != 1 or info["expires_at"] < datetime.now().strftime("%Y-%m-%d %H:%M:%S"):
        return jsonify({"status": "error", "error": "invalid_token"}), 401
    otps = get_otps_by_number(number)
    if not otps:
        return jsonify({"status": "not_found", "data": {"number": number, "total_otps": 0, "otps": []}})
    formatted = []
    for o in otps:
        formatted.append({
            "otp": o["otp"],
            "timestamp": o["timestamp"],
            "service": o["service"],
            "country": o["country"],
            "country_code": o.get("country_code", ""),
            "message": o["full_message"]
        })
    return jsonify({"status": "success", "data": {"number": number, "total_otps": len(formatted), "otps": formatted}})

@api_app.route('/latest_otp', methods=['GET'])
def latest_otp_api():
    token = request.args.get('token')
    number = request.args.get('number')
    if not token or not number:
        return jsonify({"status": "error", "message": "Token and number required"}), 400
    info = get_token_info(token)
    if not info or info["is_active"] != 1:
        return jsonify({"status": "error", "error": "invalid_token"}), 401
    otps = get_otps_by_number(number, limit=1)
    if not otps:
        return jsonify({"status": "not_found", "data": {"number": number, "otp": None}})
    o = otps[0]
    return jsonify({
        "status": "success",
        "data": {
            "number": number,
            "otp": o["otp"],
            "timestamp": o["timestamp"],
            "service": o["service"],
            "country": o["country"],
            "country_code": o.get("country_code", ""),
            "message": o["full_message"]
        }
    })

@api_app.route('/stats', methods=['GET'])
def api_stats():
    token = request.args.get('token')
    if not token:
        return jsonify({"status": "error", "message": "Token required"}), 400
    info = get_token_info(token)
    if not info or info["is_active"] != 1:
        return jsonify({"status": "error", "error": "invalid_token"}), 401
    return jsonify({
        "status": "success",
        "data": {
            "total_otps": get_otp_count(),
            "total_tokens": get_token_count(),
            "active_tokens": get_active_count()
        }
    })

@api_app.route('/check_token', methods=['GET'])
def check_token_api():
    token = request.args.get('token')
    if not token:
        return jsonify({"status": "error", "error": "missing_token"}), 400
    info = get_token_info(token)
    if not info:
        return jsonify({"status": "error", "error": "invalid_token"}), 401
    is_valid = info["is_active"] == 1 and info["expires_at"] > datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return jsonify({
        "status": "success",
        "data": {
            "token": token,
            "is_valid": is_valid,
            "name": info["name"],
            "expires_at": info["expires_at"],
            "is_active": bool(info["is_active"])
        }
    })

def start_api_server():
    logger.info(f"🚀 Starting API server on {API_HOST}:{API_PORT}...")
    api_app.run(host=API_HOST, port=API_PORT, debug=False, use_reloader=False)

# ================= TELEGRAM HANDLERS =================
def admin_only(func):
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE):
        if update.effective_user.id not in ADMIN_IDS:
            return
        return await func(update, context)
    return wrapper

@admin_only
async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🤖 <b>OTP Bot Active</b>\n\n"
        "📌 <b>Commands:</b>\n"
        "/panel - Open API Management Panel\n"
        "/stats - View bot statistics",
        parse_mode="HTML"
    )

@admin_only
async def stats_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        f"📊 <b>Bot Statistics</b>\n\n"
        f"📈 Total OTPs: <b>{get_otp_count()}</b>\n"
        f"🔑 Total Tokens: <b>{get_token_count()}</b>\n"
        f"🟢 Active: <b>{get_active_count()}</b>\n"
        f"🔴 Inactive: <b>{get_inactive_count()}</b>"
    )
    await update.message.reply_text(text, parse_mode="HTML")

@admin_only
async def panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message:
        send_func = update.message.reply_text
    elif update.callback_query:
        query = update.callback_query
        await query.answer()
        send_func = query.edit_message_text
    else:
        return

    keyboard = [
        [InlineKeyboardButton("➕ New Token", callback_data="new_token")],
        [InlineKeyboardButton("📋 List Tokens", callback_data="list_tokens")],
        [InlineKeyboardButton("ℹ️ Token Info", callback_data="token_info")],
        [InlineKeyboardButton("❌ Remove Token", callback_data="remove_token")],
        [InlineKeyboardButton("✅ Enable Token", callback_data="enable_token")],
        [InlineKeyboardButton("📊 Stats", callback_data="stats")],
        [InlineKeyboardButton("🔄 Refresh", callback_data="refresh_panel")],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    text = (
        f"🤖 <b>API Management Panel</b>\n\n"
        f"📊 Total Tokens: <b>{get_token_count()}</b>\n"
        f"🟢 Active: <b>{get_active_count()}</b>\n"
        f"🔴 Inactive: <b>{get_inactive_count()}</b>\n"
        f"🔑 Total OTPs: <b>{get_otp_count()}</b>"
    )
    await send_func(text, reply_markup=reply_markup, parse_mode="HTML")

@admin_only
async def new_token_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    keyboard = [
        [InlineKeyboardButton("⏰ 7 Days", callback_data="new_token_7")],
        [InlineKeyboardButton("🚀 30 Days", callback_data="new_token_30")],
        [InlineKeyboardButton("🎮 90 Days", callback_data="new_token_90")],
        [InlineKeyboardButton("✨ Custom Date", callback_data="new_token_custom")],
        [InlineKeyboardButton("🔙 Back", callback_data="panel")],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text(
        "➕ <b>Create New Token</b>\n\nChoose expiry duration:",
        reply_markup=reply_markup,
        parse_mode="HTML"
    )

@admin_only
async def create_token_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    try:
        if query.data.startswith("new_token_"):
            days_map = {"7": 7, "30": 30, "90": 90}
            if query.data in ["new_token_7", "new_token_30", "new_token_90"]:
                days = days_map[query.data.split("_")[2]]
                token, created, expires = create_token(f"Token_{datetime.now().strftime('%Y%m%d')}", days)
                msg = (
                    f"✅ <b>New API token created!</b>\n\n"
                    f"ℹ️ Name: <code>Token_{datetime.now().strftime('%Y%m%d')}</code>\n"
                    f"🔑 Token: <code>{token}</code>\n"
                    f"📅 Created: {created}\n"
                    f"⏰ Expires: {expires}\n"
                    f"🟢 Status: Active\n\n"
                    f"📌 Usage:\n"
                    f"<code>/get_otp?number=NUMBER&token={token}</code>"
                )
                await query.message.reply_text(msg, parse_mode="HTML")
                await query.edit_message_text(
                    "✅ Token created successfully! Check the new message above.",
                    reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="panel")]])
                )
            elif query.data == "new_token_custom":
                context.user_data["awaiting_custom_token"] = True
                text = "✨ <b>Create Token with Custom Date</b>\n\nSend: <code>Name|YYYY-MM-DD</code>\nExample: <code>MyApp|2026-12-31</code>"
                keyboard = [[InlineKeyboardButton("❌ Cancel", callback_data="panel")]]
                await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="HTML")
    except Exception as e:
        logger.error(f"❌ Error in create_token_callback: {e}")
        await query.message.reply_text("❌ Failed to create token. Please try again.", parse_mode="HTML")

@admin_only
async def handle_custom_token(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.user_data.get("awaiting_custom_token"):
        return
    text = update.message.text.strip()
    context.user_data["awaiting_custom_token"] = False
    if "|" in text:
        name, date_str = text.split("|", 1)
        name = name.strip()
        date_str = date_str.strip()
    else:
        name = f"Token_{datetime.now().strftime('%Y%m%d')}"
        date_str = text
    try:
        expiry_date = datetime.strptime(date_str, "%Y-%m-%d").strftime("%Y-%m-%d %H:%M:%S")
        token, created, expires = create_token_with_date(name, expiry_date)
        msg = (
            f"✅ <b>New API token created!</b>\n\n"
            f"ℹ️ Name: <code>{name}</code>\n"
            f"🔑 Token: <code>{token}</code>\n"
            f"📅 Created: {created}\n"
            f"⏰ Expires: {expires}\n"
            f"🟢 Status: Active\n\n"
            f"📌 Usage:\n"
            f"<code>/get_otp?number=NUMBER&token={token}</code>"
        )
        await update.message.reply_text(msg, parse_mode="HTML")
        await update.message.reply_text("✅ Token created! You can see it in the list.", parse_mode="HTML")
    except ValueError:
        await update.message.reply_text("❌ Invalid date format. Use YYYY-MM-DD", parse_mode="HTML")

@admin_only
async def list_tokens(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    tokens = get_all_tokens()
    if not tokens:
        await query.edit_message_text(
            "⚠️ No tokens found.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="panel")]])
        )
        return
    text = f"📋 <b>API Tokens ({len(tokens)} total)</b>\n\n"
    for i, t in enumerate(tokens[:10], 1):
        status = "🟢" if t["is_active"] == 1 and t["expires_at"] > datetime.now().strftime("%Y-%m-%d %H:%M:%S") else "🔴"
        text += f"{status} #{i}: <b>{t['name']}</b>\n"
        text += f"<code>{t['token'][:12]}...</code>\n"
        text += f"📅 Expires: {t['expires_at']}\n\n"
    keyboard = [[InlineKeyboardButton("🔙 Back", callback_data="panel")]]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="HTML")

@admin_only
async def token_info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data["awaiting_token_info"] = True
    text = "ℹ️ Send the token you want info about."
    keyboard = [[InlineKeyboardButton("❌ Cancel", callback_data="panel")]]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="HTML")

@admin_only
async def handle_token_info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.user_data.get("awaiting_token_info"):
        return
    token = update.message.text.strip()
    context.user_data["awaiting_token_info"] = False
    info = get_token_info(token)
    if not info:
        await update.message.reply_text("❌ Token not found.", parse_mode="HTML")
        return
    status = "🟢" if info["is_active"] == 1 and info["expires_at"] > datetime.now().strftime("%Y-%m-%d %H:%M:%S") else "🔴"
    text = (
        f"ℹ️ <b>Token Information</b>\n\n"
        f"🏷️ Name: <b>{info['name']}</b>\n"
        f"🔑 Token: <code>{info['token']}</code>\n"
        f"📊 Status: {status}\n"
        f"📅 Created: {info['created_at']}\n"
        f"⏰ Expires: {info['expires_at']}\n"
        f"👤 Created by: {info['created_by']}"
    )
    keyboard = [[InlineKeyboardButton("🔙 Back", callback_data="panel")]]
    await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="HTML")

@admin_only
async def remove_token(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data["awaiting_remove_token"] = True
    text = "❌ <b>Send the token you want to deactivate.</b>\n\n⚠️ This action can be undone with Enable Token."
    keyboard = [[InlineKeyboardButton("❌ Cancel", callback_data="panel")]]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="HTML")

@admin_only
async def handle_remove_token(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.user_data.get("awaiting_remove_token"):
        return
    token = update.message.text.strip()
    context.user_data["awaiting_remove_token"] = False
    info = get_token_info(token)
    if not info:
        await update.message.reply_text("❌ Token not found.", parse_mode="HTML")
        return
    deactivate_token(token)
    await update.message.reply_text(f"✅ Token <code>{token[:12]}...</code> deactivated.", parse_mode="HTML")

@admin_only
async def enable_token(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data["awaiting_enable_token"] = True
    text = "✅ Send the token you want to reactivate."
    keyboard = [[InlineKeyboardButton("❌ Cancel", callback_data="panel")]]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="HTML")

@admin_only
async def handle_enable_token(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.user_data.get("awaiting_enable_token"):
        return
    token = update.message.text.strip()
    context.user_data["awaiting_enable_token"] = False
    info = get_token_info(token)
    if not info:
        await update.message.reply_text("❌ Token not found.", parse_mode="HTML")
        return
    activate_token(token)
    await update.message.reply_text(f"✅ Token <code>{token[:12]}...</code> reactivated.", parse_mode="HTML")

@admin_only
async def stats_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    text = (
        f"📊 <b>Bot Statistics</b>\n\n"
        f"📈 Total OTPs: <b>{get_otp_count()}</b>\n"
        f"🔑 Total Tokens: <b>{get_token_count()}</b>\n"
        f"🟢 Active: <b>{get_active_count()}</b>\n"
        f"🔴 Inactive: <b>{get_inactive_count()}</b>"
    )
    keyboard = [[InlineKeyboardButton("🔙 Back", callback_data="panel")]]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="HTML")

@admin_only
async def refresh_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await panel(update, context)

async def ignore_non_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    return

# ================= GLOBAL VARIABLES =================
page = None
browser = None
context = None

# ================= MAIN =================
def main():
    global page, browser, context
    
    if not BOT_TOKEN:
        logger.critical("❌ BOT_TOKEN not set!")
        sys.exit(1)
    
    init_db()
    
    # API সার্ভার চালু করুন
    threading.Thread(target=start_api_server, daemon=True).start()
    time.sleep(2)
    logger.info(f"🌐 API Server running on http://{API_HOST}:{API_PORT}")

    # টেলিগ্রাম বট
    application = Application.builder().token(BOT_TOKEN).build()

    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("panel", panel))
    application.add_handler(CommandHandler("stats", stats_text))

    application.add_handler(CallbackQueryHandler(new_token_menu, pattern="^new_token$"))
    application.add_handler(CallbackQueryHandler(create_token_callback, pattern="^new_token_(7|30|90|custom)$"))
    application.add_handler(CallbackQueryHandler(list_tokens, pattern="^list_tokens$"))
    application.add_handler(CallbackQueryHandler(token_info, pattern="^token_info$"))
    application.add_handler(CallbackQueryHandler(remove_token, pattern="^remove_token$"))
    application.add_handler(CallbackQueryHandler(enable_token, pattern="^enable_token$"))
    application.add_handler(CallbackQueryHandler(stats_callback, pattern="^stats$"))
    application.add_handler(CallbackQueryHandler(refresh_panel, pattern="^refresh_panel$"))
    application.add_handler(CallbackQueryHandler(panel, pattern="^panel$"))

    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_custom_token))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_token_info))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_remove_token))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_enable_token))

    application.add_handler(MessageHandler(filters.ALL, ignore_non_admin), group=1)

    # মেইন ইভেন্ট লুপ
    loop = asyncio.get_event_loop()
    loop.create_task(monitor_loop())
    loop.create_task(watchdog_task())

    logger.info("=" * 60)
    logger.info("🚀 BOT STARTED SUCCESSFULLY!")
    logger.info("📱 Chrome will open in MOBILE VIEW (375x812)")
    logger.info("👀 Watch the browser window to see live actions")
    logger.info("📸 Screenshots saved in HADI_SMS_DATA folder")
    logger.info("🔄 Refreshing every 5 seconds")
    logger.info("=" * 60)
    
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
