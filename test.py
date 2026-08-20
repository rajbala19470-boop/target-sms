import asyncio
import re
import os
import sys
import json
import sqlite3
import logging
import threading
import secrets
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
HEADLESS = os.getenv("HEADLESS", "False").lower() == "true"   # False রাখলে ব্রাউজার দেখা যাবে
SLOW_MO = int(os.getenv("SLOW_MO", 500))                     # 500ms ধীরে চলবে
RESTART_TIMEOUT = int(os.getenv("RESTART_TIMEOUT", 120))
RESTART_COOLDOWN = 300

# ================= MOBILE VIEWPORT =================
VIEWPORT = {
    'width': int(os.getenv("VIEWPORT_WIDTH", 375)),   # iPhone SE/12
    'height': int(os.getenv("VIEWPORT_HEIGHT", 812))
}
DEVICE_SCALE = float(os.getenv("DEVICE_SCALE", 2.0))

# ================= COUNTRY MAP (সংক্ষিপ্ত) =================
# (আগের মতোই থাকবে, স্পেস বাঁচাতে এখনে না দিয়ে পুরোনো কোড থেকে নিন)

# ... (বাকি কান্ট্রি ম্যাপ, ডাটাবেস ফাংশন, OTP এক্সট্র্যাকশন ইত্যাদি আগের মতোই থাকবে) ...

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

# ================= LOG STEP FUNCTION =================
async def log_step(message, emoji="▶️"):
    logger.info(f"{emoji} {message}")
    try:
        if page:
            await page.evaluate(f"console.log('🟢 {message}')")
    except:
        pass

# ================= LOGIN & GO TO STATS (FIXED) =================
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
            "--disable-web-security",
            "--disable-features=IsolateOrigins,site-per-process",
        ]
    )
    
    context = await browser.new_context(
        viewport=VIEWPORT,
        device_scale_factor=DEVICE_SCALE,
        user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1"
    )
    page = await context.new_page()
    
    page.on("console", lambda msg: logger.info(f"🌐 Browser Console: {msg.text}"))
    page.on("pageerror", lambda err: logger.error(f"❌ Page Error: {err}"))

    try:
        # STEP 1: লগইন পেজ
        await log_step("Navigating to login page...", "🌐")
        await page.goto(LOGIN_URL, wait_until="domcontentloaded", timeout=30000)
        await page.screenshot(path=os.path.join(DATA_FOLDER, "01_login_page.png"))
        logger.info("✅ Login page loaded!")

        # STEP 2: ক্রেডেনশিয়াল
        await log_step("Filling username and password...", "✍️")
        await page.fill("input[name='username']", USERNAME)
        await page.fill("input[name='password']", PASSWORD)
        await page.screenshot(path=os.path.join(DATA_FOLDER, "02_credentials_filled.png"))

        # STEP 3: ক্যাপচা
        await log_step("Looking for captcha...", "🧩")
        body = await page.inner_text("body")
        match = re.search(r"(\d+)\s*\+\s*(\d+)\s*=\s*\?", body)
        if match:
            answer = int(match.group(1)) + int(match.group(2))
            logger.info(f"✅ Captcha: {match.group(1)} + {match.group(2)} = {answer}")
            await page.fill("input[name='capt']", str(answer))
            await page.screenshot(path=os.path.join(DATA_FOLDER, "03_captcha_filled.png"))
        else:
            logger.warning("⚠️ Captcha not found! Taking screenshot...")
            await page.screenshot(path=os.path.join(DATA_FOLDER, "03_captcha_not_found.png"))

        # STEP 4: লগইন ক্লিক
        await log_step("Clicking login button...", "🚀")
        async with page.expect_navigation(wait_until="networkidle", timeout=30000):
            await page.click("button.login100-form-btn")
        
        current_url = page.url
        logger.info(f"📍 After login, URL: {current_url}")
        await page.screenshot(path=os.path.join(DATA_FOLDER, "04_after_login.png"))
        
        if "login" in current_url.lower():
            logger.error("❌ Still on login page after click!")
            await browser.close()
            return False

        # ===== 🔥 ফিক্স: হোমপেজ ভিজিট + ৩ সেকেন্ড অপেক্ষা =====
        await log_step("Visiting homepage to activate session...", "🏠")
        await page.goto("http://smshadi.net/", wait_until="domcontentloaded", timeout=20000)
        await page.screenshot(path=os.path.join(DATA_FOLDER, "05_homepage.png"))
        logger.info("✅ Homepage loaded!")

        wait_seconds = 3
        logger.info(f"⏳ Waiting {wait_seconds} seconds for session to stabilize...")
        await page.wait_for_timeout(wait_seconds * 1000)

        # ড্যাশবোর্ড এলিমেন্ট চেক (ঐচ্ছিক)
        try:
            await page.wait_for_selector("text=Dashboard, text=Welcome, text=SMSCDR", timeout=8000)
            logger.info("✅ Dashboard/Homepage confirmed. Session activated!")
        except:
            logger.warning("⚠️ Dashboard element not found, but continuing...")

        # ===== এখন স্ট্যাটস পেজে যান =====
        await log_step("Navigating to stats page...", "📊")
        await page.goto(STATS_URL, wait_until="networkidle", timeout=30000)
        await page.screenshot(path=os.path.join(DATA_FOLDER, "06_stats_page.png"))
        logger.info("✅ Stats page loaded!")

        if "login" in page.url.lower():
            logger.error("❌ Redirected to login after visiting stats!")
            await browser.close()
            return False

        # টেবিল চেক
        await log_step("Checking for stats table...", "🔍")
        try:
            await page.wait_for_selector("table#dt, table.data-tbl-boxy, table", timeout=10000)
            logger.info("✅ Stats table found!")
            await page.screenshot(path=os.path.join(DATA_FOLDER, "07_table_found.png"))
        except:
            logger.warning("⚠️ Stats table not found, but proceeding.")
            await page.screenshot(path=os.path.join(DATA_FOLDER, "07_table_not_found.png"))

        # কুকি সেভ
        await log_step("Saving cookies...", "🍪")
        await context.storage_state(path=COOKIE_FILE)
        logger.info(f"🍪 Cookies saved to {COOKIE_FILE}")

        # শো রিপোর্ট ক্লিক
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

        table = soup.select_one('table#dt') or soup.select_one('table.data-tbl-boxy') or soup.find('table')
        if not table:
            logger.warning("⚠️ No table found")
            return False, None

        tbody = table.find('tbody')
        if not tbody:
            logger.warning("⚠️ No tbody found")
            return False, None

        rows = tbody.find_all('tr')
        if rows and len(rows) > 0:
            rows = rows[:-1]  # remove totals row

        total_rows = len(rows)
        if total_rows > 0:
            logger.info(f"📊 Found {total_rows} data rows")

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

# ================= API SERVER (সংক্ষিপ্ত) =================
api_app = Flask(__name__)

@api_app.route('/ping', methods=['GET'])
def ping():
    return jsonify({"status": "ok", "message": "API is running!"})

@api_app.route('/all_otp', methods=['GET'])
def all_otp_api():
    token = request.args.get('token')
    if not token:
        return jsonify({"status": "error", "error": "missing_token"}), 400
    info = get_token_info(token)
    if not info or info["is_active"] != 1 or info["expires_at"] < datetime.now().strftime("%Y-%m-%d %H:%M:%S"):
        return jsonify({"status": "error", "error": "invalid_token"}), 401
    rows = get_all_otps(50)
    formatted = [{
        "number": row.get("number", ""),
        "otp": row.get("otp", ""),
        "timestamp": row.get("timestamp", ""),
        "service": row.get("service", "UNKNOWN"),
        "country": row.get("country", "Unknown"),
        "country_code": row.get("country_code", ""),
        "message": row.get("full_message", "")
    } for row in rows]
    return jsonify({"status": "success", "data": {"total": len(formatted), "otps": formatted}})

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
    formatted = [{
        "otp": o["otp"],
        "timestamp": o["timestamp"],
        "service": o["service"],
        "country": o["country"],
        "country_code": o.get("country_code", ""),
        "message": o["full_message"]
    } for o in otps]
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

# ================= TELEGRAM HANDLERS (সংক্ষিপ্ত) =================
# (আগের মতোই থাকবে, স্পেস বাঁচাতে এখানে পুরোটা না দিয়ে বলছি আগের কোড থেকে কপি করুন)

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
    threading.Thread(target=start_api_server, daemon=True).start()
    time.sleep(2)
    logger.info(f"🌐 API Server running on http://{API_HOST}:{API_PORT}")

    application = Application.builder().token(BOT_TOKEN).build()
    # ... (হ্যান্ডলার রেজিস্ট্রেশন আগের মতো) ...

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
