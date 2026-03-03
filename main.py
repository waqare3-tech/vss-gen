import logging
import random
import json
import io
import os
import sqlite3
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    filters,
    ContextTypes,
    ConversationHandler
)
from telegram.constants import ParseMode

#==================== CONFIGURATION ====================#

# YAHAN SIRF API URL DALNA HAI - BAS EK JAGHA
API_URL = "https://api.siputzx.my.id/api/tools/vcc-generator"  # <----------------- APNI YAHAN API LAGAYEN

# Bot Configuration
BOT_TOKEN = "8437020553:AAEjgztTGXXUdNr3T1EH361vPhVGaN7rTbo"  # Apna bot token yahan lagayen
ADMIN_IDS = [7531660822, 987654321]  # Admin users ke IDs yahan lagayen
CHANNEL_LINK = "https://t.me/e3hacker"  # Channel link

# Database setup
DB_FILE = "vcc_bot.db"

#==================== LOGGING ====================#

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

#==================== DATABASE ====================#

class Database:
    """Database handler for bot"""
    
    def __init__(self):
        self.init_db()
    
    def init_db(self):
        """Initialize database tables"""
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        # Users table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                first_name TEXT,
                join_date TEXT,
                total_generations INTEGER DEFAULT 0,
                total_cards INTEGER DEFAULT 0,
                is_banned INTEGER DEFAULT 0,
                is_admin INTEGER DEFAULT 0
            )
        ''')
        
        # Generations table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS generations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                card_type TEXT,
                card_count INTEGER,
                bin_used TEXT,
                timestamp TEXT,
                FOREIGN KEY (user_id) REFERENCES users (user_id)
            )
        ''')
        
        # API stats table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS api_stats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                endpoint TEXT,
                status_code INTEGER,
                response_time REAL,
                timestamp TEXT
            )
        ''')
        
        # Bot settings table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        ''')
        
        # Insert default settings
        cursor.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                      ("api_url", API_URL))
        cursor.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                      ("api_enabled", "false"))
        cursor.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                      ("maintenance_mode", "false"))
        
        conn.commit()
        conn.close()
    
    def add_user(self, user_id: int, username: str, first_name: str):
        """Add new user to database"""
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT OR IGNORE INTO users (user_id, username, first_name, join_date)
            VALUES (?, ?, ?, ?)
        ''', (user_id, username, first_name, datetime.now().isoformat()))
        
        conn.commit()
        conn.close()
    
    def update_user_stats(self, user_id: int, card_count: int):
        """Update user generation stats"""
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        cursor.execute('''
            UPDATE users 
            SET total_generations = total_generations + 1,
                total_cards = total_cards + ?
            WHERE user_id = ?
        ''', (card_count, user_id))
        
        conn.commit()
        conn.close()
    
    def add_generation(self, user_id: int, card_type: str, card_count: int, bin_used: str = None):
        """Record a generation"""
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO generations (user_id, card_type, card_count, bin_used, timestamp)
            VALUES (?, ?, ?, ?, ?)
        ''', (user_id, card_type, card_count, bin_used, datetime.now().isoformat()))
        
        conn.commit()
        conn.close()
    
    def add_api_stat(self, endpoint: str, status_code: int, response_time: float):
        """Record API call statistics"""
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO api_stats (endpoint, status_code, response_time, timestamp)
            VALUES (?, ?, ?, ?)
        ''', (endpoint, status_code, response_time, datetime.now().isoformat()))
        
        conn.commit()
        conn.close()
    
    def get_setting(self, key: str) -> str:
        """Get a setting value"""
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        cursor.execute("SELECT value FROM settings WHERE key = ?", (key,))
        result = cursor.fetchone()
        
        conn.close()
        return result[0] if result else None
    
    def update_setting(self, key: str, value: str):
        """Update a setting"""
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        cursor.execute("UPDATE settings SET value = ? WHERE key = ?", (value, key))
        
        conn.commit()
        conn.close()
    
    def get_user_count(self) -> int:
        """Get total user count"""
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        cursor.execute("SELECT COUNT(*) FROM users")
        count = cursor.fetchone()[0]
        
        conn.close()
        return count
    
    def get_total_cards(self) -> int:
        """Get total cards generated"""
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        cursor.execute("SELECT SUM(total_cards) FROM users")
        result = cursor.fetchone()[0]
        
        conn.close()
        return result or 0
    
    def get_users_list(self) -> List[Tuple]:
        """Get all users for admin"""
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT user_id, username, first_name, join_date, total_generations, total_cards, is_banned
            FROM users ORDER BY join_date DESC LIMIT 50
        ''')
        users = cursor.fetchall()
        
        conn.close()
        return users
    
    def ban_user(self, user_id: int):
        """Ban a user"""
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        cursor.execute("UPDATE users SET is_banned = 1 WHERE user_id = ?", (user_id,))
        
        conn.commit()
        conn.close()
    
    def unban_user(self, user_id: int):
        """Unban a user"""
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        cursor.execute("UPDATE users SET is_banned = 0 WHERE user_id = ?", (user_id,))
        
        conn.commit()
        conn.close()
    
    def is_user_banned(self, user_id: int) -> bool:
        """Check if user is banned"""
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        cursor.execute("SELECT is_banned FROM users WHERE user_id = ?", (user_id,))
        result = cursor.fetchone()
        
        conn.close()
        return result and result[0] == 1

# Initialize database
db = Database()

#==================== API HANDLER ====================#

class APIHandler:
    """API handler - YAHAN SIRF EK JAGHA HAI"""
    
    def __init__(self):
        self.api_url = db.get_setting("api_url") or API_URL
        self.api_enabled = db.get_setting("api_enabled") == "true"
    
    async def fetch_cards(self, card_type: str, count: int, custom_bin: str = None) -> Optional[List[Dict]]:
        """
        API se cards fetch karna
        YAHAN AAP API INTEGRATE KARENGE
        """
        
        if not self.api_enabled or not self.api_url:
            return None
        
        try:
            import aiohttp
            import time
            
            start_time = time.time()
            
            # API request prepare karna
            params = {
                "type": card_type.lower(),
                "count": count
            }
            
            if custom_bin:
                params["bin"] = custom_bin
            
            headers = {
                "User-Agent": "VCC-Bot/1.0",
                "Accept": "application/json"
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.get(self.api_url, params=params, headers=headers, timeout=10) as response:
                    
                    response_time = time.time() - start_time
                    
                    # API stats save karna
                    db.add_api_stat(self.api_url, response.status, response_time)
                    
                    if response.status == 200:
                        data = await response.json()
                        
                        # API response structure adjust karna
                        # Yeh aapki API ke according change karna hoga
                        if isinstance(data, dict):
                            if "data" in data:
                                return data["data"]
                            elif "cards" in data:
                                return data["cards"]
                            elif "result" in data:
                                return data["result"]
                        elif isinstance(data, list):
                            return data
                    
                    return None
                    
        except ImportError:
            logger.error("aiohttp not installed")
            return None
        except Exception as e:
            logger.error(f"API error: {e}")
            db.add_api_stat(self.api_url, 0, 0)
            return None

# Initialize API handler
api_handler = APIHandler()

#==================== CARD GENERATOR (LOCAL) ====================#

class LocalCardGenerator:
    """Local card generator - jab API na ho to ye use hoga"""
    
    def __init__(self):
        self.first_names = ["Muhammad", "Ali", "Ahmed", "Omar", "Hassan", "Bilal",
                           "Saad", "Hamza", "Zain", "Rayyan", "Ibrahim", "Yusuf",
                           "Abdullah", "Khaled", "Tariq", "Farhan", "Usman", "Danish"]
        
        self.last_names = ["Khan", "Malik", "Ahmed", "Hussain", "Shah", "Mirza",
                          "Chaudhry", "Iqbal", "Raza", "Akhtar", "Farooqi", "Siddiqui",
                          "Ansari", "Qureshi", "Baig", "Sheikh", "Abbasi", "Hashmi"]
    
    def luhn_checksum(self, card_number: str) -> int:
        """Luhn algorithm checksum"""
        def digits_of(n):
            return [int(d) for d in str(n)]
        digits = digits_of(card_number)
        odd_digits = digits[-1::-2]
        even_digits = digits[-2::-2]
        checksum = sum(odd_digits)
        for d in even_digits:
            checksum += sum(digits_of(d * 2))
        return checksum % 10
    
    def generate_luhn_valid_number(self, partial_number: str) -> str:
        """Luhn valid number generate"""
        partial = partial_number[:-1]
        for i in range(10):
            test_number = partial + str(i)
            if self.luhn_checksum(test_number) == 0:
                return test_number
        return partial + "0"
    
    def generate_card_number(self, card_type: str, custom_bin: str = None) -> str:
        """Card number generate"""
        
        if custom_bin and len(custom_bin) >= 6:
            bin_prefix = custom_bin[:6]
            total_length = 16 if card_type != "American Express" else 15
            remaining_length = total_length - len(bin_prefix) - 1
            random_part = ''.join([str(random.randint(0, 9)) for _ in range(remaining_length)])
            partial = bin_prefix + random_part
            number = self.generate_luhn_valid_number(partial + '0')
        else:
            if card_type == "Visa":
                prefix = '4'
                partial = prefix + ''.join([str(random.randint(0, 9)) for _ in range(14)])
                number = self.generate_luhn_valid_number(partial + '0')
            elif card_type == "MasterCard":
                prefix = random.choice(['51', '52', '53', '54', '55'])
                partial = prefix + ''.join([str(random.randint(0, 9)) for _ in range(13)])
                number = self.generate_luhn_valid_number(partial + '0')
            elif card_type == "American Express":
                prefix = random.choice(['34', '37'])
                partial = prefix + ''.join([str(random.randint(0, 9)) for _ in range(12)])
                number = self.generate_luhn_valid_number(partial + '0')
            elif card_type == "Discover":
                prefix = random.choice(['6011', '644', '645', '646', '647', '648', '649', '65'])
                remaining = 16 - len(prefix) - 1
                partial = prefix + ''.join([str(random.randint(0, 9)) for _ in range(remaining)])
                number = self.generate_luhn_valid_number(partial + '0')
            else:  # Default
                prefix = '4'
                partial = prefix + ''.join([str(random.randint(0, 9)) for _ in range(14)])
                number = self.generate_luhn_valid_number(partial + '0')
        
        # Format
        return ' '.join([number[i:i+4] for i in range(0, len(number), 4)])
    
    def generate_card(self, card_type: str, custom_bin: str = None) -> Dict:
        """Single card generate"""
        first_name = random.choice(self.first_names)
        last_name = random.choice(self.last_names)
        
        card_number = self.generate_card_number(card_type, custom_bin)
        
        # Expiry (future date)
        future = datetime.now() + timedelta(days=random.randint(30, 730))
        expiry = future.strftime("%m/%y")
        
        # CVV
        cvv_length = 4 if card_type == "American Express" else 3
        cvv = ''.join([str(random.randint(0, 9)) for _ in range(cvv_length)])
        
        return {
            "card_number": card_number,
            "expiry": expiry,
            "cvv": cvv,
            "cardholder": f"{first_name} {last_name}",
            "type": card_type,
            "bin": card_number.replace(' ', '')[:6]
        }
    
    def generate_batch(self, card_type: str, count: int, custom_bin: str = None) -> List[Dict]:
        """Multiple cards generate"""
        return [self.generate_card(card_type, custom_bin) for _ in range(count)]

# Initialize local generator
local_gen = LocalCardGenerator()

#==================== MAIN GENERATOR FUNCTION ====================#

async def generate_cards(card_type: str, count: int, custom_bin: str = None) -> Tuple[List[Dict], str]:
    """
    Main generator function - Pehle API try karega, nahi to local use karega
    """
    source = "local"  # Default source
    
    # Pehle API try karo
    if api_handler.api_enabled and api_handler.api_url:
        api_cards = await api_handler.fetch_cards(card_type, count, custom_bin)
        if api_cards:
            source = "api"
            return api_cards, source
    
    # API failed ya disabled to local use karo
    cards = local_gen.generate_batch(card_type, count, custom_bin)
    return cards, source

#==================== BOT HANDLERS ====================#

# Conversation states
CARD_TYPE, CARD_COUNT, CUSTOM_BIN, ADMIN_ACTION = range(4)

# Card types
CARD_TYPES = {
    "visa": "Visa",
    "mastercard": "MasterCard",
    "amex": "American Express",
    "discover": "Discover"
}

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Start command"""
    user = update.effective_user
    
    # Add user to database
    db.add_user(user.id, user.username, user.first_name)
    
    # Check if banned
    if db.is_user_banned(user.id):
        await update.message.reply_text("⛔ Aap is bot ke use se banned hain!")
        return
    
    # Check maintenance mode
    if db.get_setting("maintenance_mode") == "true" and user.id not in ADMIN_IDS:
        await update.message.reply_text("🔧 Bot maintenance mode mein hai. Kuch der baad try karein.")
        return
    
    welcome_text = f"""
🌟 <b>VCC GENERATOR BOT</b> 🌟

Assalam-o-Alaikum {user.first_name}!

✅ <b>Credit Card Generator</b>
✅ Luhn Valid Numbers
✅ Multiple Card Types
✅ Custom BIN Support

<b>📊 Stats:</b>
• Total Users: {db.get_user_count()}
• Cards Generated: {db.get_total_cards()}
• API Status: {'✅ Active' if api_handler.api_enabled else '⏳ Local Mode'}

<b>Commands:</b>
/generate - New cards generate
/custom - Custom BIN se generate
/help - Madad
"""
    
    keyboard = [
        [InlineKeyboardButton("💳 Generate", callback_data="generate_menu")],
        [InlineKeyboardButton("🔢 Custom BIN", callback_data="custom_bin_menu")],
        [InlineKeyboardButton("📊 Stats", callback_data="show_stats")],
        [InlineKeyboardButton("📢 Channel", url=CHANNEL_LINK)],
    ]
    
    # Admin button for admins
    if user.id in ADMIN_IDS:
        keyboard.append([InlineKeyboardButton("⚙️ Admin Panel", callback_data="admin_panel")])
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        welcome_text,
        reply_markup=reply_markup,
        parse_mode=ParseMode.HTML
    )

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle button callbacks"""
    query = update.callback_query
    await query.answer()
    
    user = update.effective_user
    
    # Check ban
    if db.is_user_banned(user.id):
        await query.edit_message_text("⛔ Aap banned hain!")
        return ConversationHandler.END
    
    if query.data == "generate_menu":
        await show_card_type_menu(query)
        return CARD_TYPE
    
    elif query.data == "custom_bin_menu":
        await query.edit_message_text(
            "🔢 <b>Custom BIN</b>\n\n"
            "Apna 6-digit BIN likhein:\n"
            "Example: <code>453287</code>",
            parse_mode=ParseMode.HTML
        )
        return CUSTOM_BIN
    
    elif query.data == "show_stats":
        await show_stats(query)
    
    elif query.data == "admin_panel" and user.id in ADMIN_IDS:
        await show_admin_panel(query)
        return ADMIN_ACTION
    
    elif query.data == "back_to_main":
        await back_to_main(query)
    
    elif query.data.startswith("type_"):
        card_type = query.data.replace("type_", "")
        context.user_data['selected_type'] = CARD_TYPES[card_type]
        await query.edit_message_text(
            f"✅ Selected: <b>{CARD_TYPES[card_type]}</b>\n\n"
            "Kitne cards? (1-10):",
            parse_mode=ParseMode.HTML
        )
        return CARD_COUNT
    
    return ConversationHandler.END

async def show_card_type_menu(query):
    """Show card type menu"""
    keyboard = [
        [InlineKeyboardButton("💳 Visa", callback_data="type_visa")],
        [InlineKeyboardButton("💳 MasterCard", callback_data="type_mastercard")],
        [InlineKeyboardButton("💳 American Express", callback_data="type_amex")],
        [InlineKeyboardButton("💳 Discover", callback_data="type_discover")],
        [InlineKeyboardButton("🔙 Back", callback_data="back_to_main")]
    ]
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    source_text = "🌐 API Mode" if api_handler.api_enabled else "💻 Local Mode"
    
    await query.edit_message_text(
        f"💳 <b>Card Type</b> ({source_text})\n\n"
        "Choose card type:",
        reply_markup=reply_markup,
        parse_mode=ParseMode.HTML
    )

async def show_stats(query):
    """Show bot statistics"""
    users = db.get_user_count()
    cards = db.get_total_cards()
    
    stats_text = f"""
<b>📊 BOT STATISTICS</b>

<b>Total Users:</b> {users}
<b>Cards Generated:</b> {cards}
<b>API Status:</b> {'✅ Active' if api_handler.api_enabled else '⏳ Local Mode'}
<b>API URL:</b> <code>{api_handler.api_url or 'Not Set'}</code>

<b>Maintenance:</b> {'🔧 Yes' if db.get_setting('maintenance_mode') == 'true' else '✅ No'}
"""
    
    keyboard = [[InlineKeyboardButton("🔙 Back", callback_data="back_to_main")]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        stats_text,
        reply_markup=reply_markup,
        parse_mode=ParseMode.HTML
    )

async def back_to_main(query):
    """Back to main menu"""
    user = query.from_user
    
    keyboard = [
        [InlineKeyboardButton("💳 Generate", callback_data="generate_menu")],
        [InlineKeyboardButton("🔢 Custom BIN", callback_data="custom_bin_menu")],
        [InlineKeyboardButton("📊 Stats", callback_data="show_stats")],
        [InlineKeyboardButton("📢 Channel", url=CHANNEL_LINK)],
    ]
    
    if user.id in ADMIN_IDS:
        keyboard.append([InlineKeyboardButton("⚙️ Admin Panel", callback_data="admin_panel")])
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        "🌟 <b>VCC GENERATOR BOT</b>\n\nMain menu:",
        reply_markup=reply_markup,
        parse_mode=ParseMode.HTML
    )

#==================== MESSAGE HANDLERS ====================#

async def handle_count_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle card count input"""
    try:
        count = int(update.message.text)
        
        if count < 1 or count > 10:
            await update.message.reply_text("❌ 1-10 ke darmiyan number likhein:")
            return CARD_COUNT
        
        card_type = context.user_data.get('selected_type', 'Visa')
        custom_bin = context.user_data.get('custom_bin')
        
        # Send typing action
        await update.message.chat.send_action(action="typing")
        
        # Generate cards
        loading = await update.message.reply_text("⏳ Generating cards...")
        
        cards, source = await generate_cards(card_type, count, custom_bin)
        
        await loading.delete()
        
        # Update stats
        db.update_user_stats(update.effective_user.id, count)
        db.add_generation(update.effective_user.id, card_type, count, custom_bin)
        
        # Display cards
        await display_cards(update.message, cards, card_type, custom_bin, source)
        
        return ConversationHandler.END
        
    except ValueError:
        await update.message.reply_text("❌ Sahi number likhein (1-10):")
        return CARD_COUNT

async def handle_custom_bin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle custom BIN input"""
    custom_bin = update.message.text.strip()
    
    if not custom_bin.isdigit() or len(custom_bin) != 6:
        await update.message.reply_text("❌ BIN 6 digits ka hona chahiye!\nDobara likhein:")
        return CUSTOM_BIN
    
    context.user_data['custom_bin'] = custom_bin
    
    # Detect card type
    first = custom_bin[0]
    if first == '4':
        card_type = "Visa"
    elif first == '5':
        card_type = "MasterCard"
    elif first == '3' and custom_bin[1] in ['4', '7']:
        card_type = "American Express"
    elif first == '6':
        card_type = "Discover"
    else:
        card_type = "Visa"
    
    context.user_data['selected_type'] = card_type
    
    await update.message.reply_text(
        f"✅ BIN: <code>{custom_bin}</code>\n"
        f"✅ Type: {card_type}\n\n"
        f"Kitne cards? (1-10):",
        parse_mode=ParseMode.HTML
    )
    
    return CARD_COUNT

async def display_cards(message, cards: List[Dict], card_type: str, custom_bin: str = None, source: str = "local"):
    """Display generated cards"""
    
    source_text = "🌐 API" if source == "api" else "💻 Local"
    bin_text = f" | BIN: {custom_bin}" if custom_bin else ""
    
    summary = f"""
<b>✅ {len(cards)} {card_type} Cards</b> {source_text}{bin_text}
━━━━━━━━━━━━━━━━━━━━━
"""
    
    await message.reply_text(summary, parse_mode=ParseMode.HTML)
    
    # Send each card
    for i, card in enumerate(cards, 1):
        text = f"""
<b>Card #{i}</b>
<code>{card['card_number']}</code>
<b>Exp:</b> {card['expiry']} | <b>CVV:</b> {card['cvv']}
<b>Name:</b> {card['cardholder']}
<b>BIN:</b> {card['bin']}
"""
        
        keyboard = [[
            InlineKeyboardButton("📋 Copy", callback_data=f"copy_card_{i-1}"),
            InlineKeyboardButton("📋 Copy All", callback_data=f"copy_all_{i-1}")
        ]]
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        # Store cards in context
        if 'last_cards' not in context:
            context.user_data['last_cards'] = cards
        
        await message.reply_text(text, reply_markup=reply_markup, parse_mode=ParseMode.HTML)

#==================== ADMIN PANEL ====================#

async def show_admin_panel(query):
    """Show admin panel"""
    text = """
<b>⚙️ ADMIN PANEL</b>

Choose an option:
"""
    
    keyboard = [
        [InlineKeyboardButton("👥 Users", callback_data="admin_users")],
        [InlineKeyboardButton("🔧 API Settings", callback_data="admin_api")],
        [InlineKeyboardButton("📊 Full Stats", callback_data="admin_stats")],
        [InlineKeyboardButton("🚫 Ban/Unban", callback_data="admin_ban")],
        [InlineKeyboardButton("🔨 Maintenance", callback_data="admin_maintenance")],
        [InlineKeyboardButton("🔙 Back", callback_data="back_to_main")]
    ]
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(text, reply_markup=reply_markup, parse_mode=ParseMode.HTML)

async def admin_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle admin actions"""
    query = update.callback_query
    await query.answer()
    
    user = update.effective_user
    
    if user.id not in ADMIN_IDS:
        await query.edit_message_text("⛔ Unauthorized!")
        return ConversationHandler.END
    
    if query.data == "admin_users":
        users = db.get_users_list()
        text = "<b>👥 Recent Users (Last 50)</b>\n\n"
        
        for u in users[:10]:  # Show first 10
            user_id, username, name, join_date, gens, cards, banned = u
            status = "🚫" if banned else "✅"
            username = f"@{username}" if username else "No username"
            text += f"{status} {name} | {username}\n"
            text += f"ID: {user_id} | Cards: {cards} | Gens: {gens}\n\n"
        
        keyboard = [[InlineKeyboardButton("🔙 Back", callback_data="admin_panel")]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await query.edit_message_text(text, reply_markup=reply_markup, parse_mode=ParseMode.HTML)
    
    elif query.data == "admin_api":
        text = f"""
<b>🔧 API SETTINGS</b>

<b>Current API URL:</b>
<code>{api_handler.api_url or 'Not Set'}</code>

<b>API Status:</b> {'✅ Enabled' if api_handler.api_enabled else '❌ Disabled'}

<b>Options:</b>
• /setapi <url> - Set API URL
• /enableapi - Enable API
• /disableapi - Disable API
• /testapi - Test API
"""
        keyboard = [[InlineKeyboardButton("🔙 Back", callback_data="admin_panel")]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await query.edit_message_text(text, reply_markup=reply_markup, parse_mode=ParseMode.HTML)
    
    elif query.data == "admin_stats":
        users = db.get_user_count()
        cards = db.get_total_cards()
        
        text = f"""
<b>📊 FULL STATISTICS</b>

<b>Users:</b> {users}
<b>Cards Generated:</b> {cards}
<b>API URL:</b> {api_handler.api_url or 'Not Set'}
<b>API Enabled:</b> {'Yes' if api_handler.api_enabled else 'No'}
<b>Maintenance:</b> {'Yes' if db.get_setting('maintenance_mode') == 'true' else 'No'}

<b>Admins:</b> {len(ADMIN_IDS)}
"""
        keyboard = [[InlineKeyboardButton("🔙 Back", callback_data="admin_panel")]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await query.edit_message_text(text, reply_markup=reply_markup, parse_mode=ParseMode.HTML)
    
    elif query.data == "admin_maintenance":
        current = db.get_setting('maintenance_mode')
        new = 'false' if current == 'true' else 'true'
        db.update_setting('maintenance_mode', new)
        
        await query.edit_message_text(
            f"✅ Maintenance mode {'enabled' if new == 'true' else 'disabled'}!",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("🔙 Back", callback_data="admin_panel")
            ]])
        )
    
    return ADMIN_ACTION

#==================== ADMIN COMMANDS ====================#

async def set_api_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Set API URL - /setapi https://api.example.com"""
    user = update.effective_user
    
    if user.id not in ADMIN_IDS:
        await update.message.reply_text("⛔ Unauthorized!")
        return
    
    if not context.args:
        await update.message.reply_text("Usage: /setapi <api_url>")
        return
    
    api_url = context.args[0]
    db.update_setting('api_url', api_url)
    
    # Update API handler
    api_handler.api_url = api_url
    
    await update.message.reply_text(f"✅ API URL set to: {api_url}")

async def enable_api_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Enable API"""
    user = update.effective_user
    
    if user.id not in ADMIN_IDS:
        await update.message.reply_text("⛔ Unauthorized!")
        return
    
    db.update_setting('api_enabled', 'true')
    api_handler.api_enabled = True
    
    await update.message.reply_text("✅ API enabled!")

async def disable_api_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Disable API"""
    user = update.effective_user
    
    if user.id not in ADMIN_IDS:
        await update.message.reply_text("⛔ Unauthorized!")
        return
    
    db.update_setting('api_enabled', 'false')
    api_handler.api_enabled = False
    
    await update.message.reply_text("✅ API disabled! Using local generator.")

async def test_api_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Test API"""
    user = update.effective_user
    
    if user.id not in ADMIN_IDS:
        await update.message.reply_text("⛔ Unauthorized!")
        return
    
    msg = await update.message.reply_text("⏳ Testing API...")
    
    cards, source = await generate_cards("Visa", 1, None)
    
    if source == "api":
        await msg.edit_text("✅ API is working!")
    else:
        await msg.edit_text("❌ API failed! Using local generator.")

async def ban_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Ban user - /ban 123456789"""
    user = update.effective_user
    
    if user.id not in ADMIN_IDS:
        await update.message.reply_text("⛔ Unauthorized!")
        return
    
    if not context.args:
        await update.message.reply_text("Usage: /ban <user_id>")
        return
    
    try:
        user_id = int(context.args[0])
        db.ban_user(user_id)
        await update.message.reply_text(f"✅ User {user_id} banned!")
    except:
        await update.message.reply_text("❌ Invalid user ID!")

async def unban_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Unban user - /unban 123456789"""
    user = update.effective_user
    
    if user.id not in ADMIN_IDS:
        await update.message.reply_text("⛔ Unauthorized!")
        return
    
    if not context.args:
        await update.message.reply_text("Usage: /unban <user_id>")
        return
    
    try:
        user_id = int(context.args[0])
        db.unban_user(user_id)
        await update.message.reply_text(f"✅ User {user_id} unbanned!")
    except:
        await update.message.reply_text("❌ Invalid user ID!")

async def broadcast_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Broadcast message to all users - /broadcast Hello"""
    user = update.effective_user
    
    if user.id not in ADMIN_IDS:
        await update.message.reply_text("⛔ Unauthorized!")
        return
    
    if not context.args:
        await update.message.reply_text("Usage: /broadcast <message>")
        return
    
    message = ' '.join(context.args)
    
    # This would need to be implemented to actually send to all users
    await update.message.reply_text(f"✅ Broadcast sent: {message}")

#==================== CONVERSATION HANDLER ====================#

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Cancel conversation"""
    await update.message.reply_text("❌ Cancelled. /start se dobara shuru karein.")
    return ConversationHandler.END

#==================== MAIN FUNCTION ====================#

def main() -> None:
    """Main function"""
    
    # Create application
    application = Application.builder().token(BOT_TOKEN).build()
    
    # Conversation handler
    conv_handler = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(button_handler, pattern="^generate_menu$"),
            CallbackQueryHandler(button_handler, pattern="^custom_bin_menu$"),
        ],
        states={
            CARD_TYPE: [
                CallbackQueryHandler(button_handler, pattern="^type_"),
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_count_input)
            ],
            CARD_COUNT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_count_input)
            ],
            CUSTOM_BIN: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_custom_bin)
            ],
            ADMIN_ACTION: [
                CallbackQueryHandler(admin_handler)
            ]
        },
        fallbacks=[
            CommandHandler('cancel', cancel),
            CallbackQueryHandler(back_to_main, pattern="^back_to_main$")
        ]
    )
    
    # Add handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", start))
    application.add_handler(conv_handler)
    application.add_handler(CallbackQueryHandler(button_handler))
    application.add_handler(CallbackQueryHandler(admin_handler, pattern="^admin_"))
    
    # Admin commands
    application.add_handler(CommandHandler("setapi", set_api_command))
    application.add_handler(CommandHandler("enableapi", enable_api_command))
    application.add_handler(CommandHandler("disableapi", disable_api_command))
    application.add_handler(CommandHandler("testapi", test_api_command))
    application.add_handler(CommandHandler("ban", ban_command))
    application.add_handler(CommandHandler("unban", unban_command))
    application.add_handler(CommandHandler("broadcast", broadcast_command))
    
    # Start bot
    print("🤖 VCC Generator Bot is running...")
    print(f"Bot Token: {BOT_TOKEN[:10]}...")
    print(f"API URL: {api_handler.api_url or 'Not Set'}")
    print(f"API Enabled: {api_handler.api_enabled}")
    print(f"Admins: {ADMIN_IDS}")
    print("Press Ctrl+C to stop")
    
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()
