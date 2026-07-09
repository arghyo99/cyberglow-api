from fastapi import FastAPI, HTTPException, Depends, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
from typing import Optional, List
import sqlite3, hashlib, jwt, time, json, asyncio, os
from datetime import datetime, timedelta

app = FastAPI(title="CyberGlow API")

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

SECRET = "cyberglow_secret_key_2026"
DB = "cyberglow.db"
security = HTTPBearer()

# ══ DB INIT ══
def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL,
        contact TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        status TEXT DEFAULT 'pending',
        is_admin INTEGER DEFAULT 0,
        otp_balance REAL DEFAULT 0.0,
        shop_balance REAL DEFAULT 0.0,
        total_otp INTEGER DEFAULT 0,
        total_earned REAL DEFAULT 0.0,
        created_at TEXT DEFAULT (datetime('now'))
    );
    CREATE TABLE IF NOT EXISTS otps (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        number TEXT NOT NULL,
        otp_code TEXT NOT NULL,
        platform TEXT,
        range_code TEXT,
        carrier TEXT,
        country TEXT,
        full_msg TEXT,
        user_id INTEGER,
        is_first INTEGER DEFAULT 1,
        reward_amount REAL DEFAULT 0.0,
        created_at TEXT DEFAULT (datetime('now'))
    );
    CREATE TABLE IF NOT EXISTS deposits (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        method TEXT NOT NULL,
        amount REAL NOT NULL,
        trx_id TEXT NOT NULL,
        status TEXT DEFAULT 'pending',
        created_at TEXT DEFAULT (datetime('now'))
    );
    CREATE TABLE IF NOT EXISTS withdraws (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        method TEXT NOT NULL,
        number TEXT NOT NULL,
        amount REAL NOT NULL,
        status TEXT DEFAULT 'pending',
        created_at TEXT DEFAULT (datetime('now'))
    );
    CREATE TABLE IF NOT EXISTS platforms (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL,
        icon TEXT,
        color TEXT,
        otp_count INTEGER DEFAULT 0,
        active INTEGER DEFAULT 1
    );
    CREATE TABLE IF NOT EXISTS ranges (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        flag TEXT,
        country_name TEXT NOT NULL,
        range_code TEXT UNIQUE NOT NULL,
        otp_count INTEGER DEFAULT 0,
        active INTEGER DEFAULT 1
    );
    CREATE TABLE IF NOT EXISTS platform_ranges (
        platform_id INTEGER,
        range_id INTEGER,
        PRIMARY KEY (platform_id, range_id)
    );
    CREATE TABLE IF NOT EXISTS active_numbers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        number TEXT NOT NULL,
        platform TEXT,
        range_code TEXT,
        country TEXT,
        expires_at TEXT NOT NULL,
        credited INTEGER DEFAULT 0,
        created_at TEXT DEFAULT (datetime('now'))
    );
    CREATE TABLE IF NOT EXISTS shop_categories (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL,
        emoji TEXT DEFAULT '📦'
    );
    CREATE TABLE IF NOT EXISTS shop_products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        category_id INTEGER,
        price REAL NOT NULL,
        stock INTEGER DEFAULT 0,
        active INTEGER DEFAULT 1
    );
    CREATE TABLE IF NOT EXISTS shop_orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        quantity INTEGER DEFAULT 1,
        total_price REAL NOT NULL,
        status TEXT DEFAULT 'completed',
        content TEXT,
        created_at TEXT DEFAULT (datetime('now'))
    );
    CREATE TABLE IF NOT EXISTS videos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        link TEXT NOT NULL,
        emoji TEXT DEFAULT '🎬',
        active INTEGER DEFAULT 1,
        created_at TEXT DEFAULT (datetime('now'))
    );
    CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT
    );
    CREATE TABLE IF NOT EXISTS payment_methods (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        number TEXT NOT NULL,
        active INTEGER DEFAULT 1
    );
    CREATE TABLE IF NOT EXISTS menu_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        key TEXT UNIQUE NOT NULL,
        label TEXT NOT NULL,
        visible INTEGER DEFAULT 1,
        sort_order INTEGER DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS broadcast_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        message TEXT NOT NULL,
        sent_to INTEGER DEFAULT 0,
        created_at TEXT DEFAULT (datetime('now'))
    );
    CREATE TABLE IF NOT EXISTS live_sms (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        number TEXT NOT NULL,
        otp_code TEXT NOT NULL,
        platform TEXT,
        range_code TEXT,
        carrier TEXT,
        country TEXT,
        full_msg TEXT,
        created_at TEXT DEFAULT (datetime('now'))
    );
    """)
    # Default settings
    defaults = [
        ('site_name','CyberGlow'),
        ('reward_type','fixed'),
        ('fixed_reward','5.00'),
        ('rate_limit','3'),
        ('poll_interval','5'),
        ('support_link','https://t.me/Arghyo2'),
        ('welcome_msg','স্বাগতম {name}! CyberGlow এ আপনাকে স্বাগতম ✨'),
        ('min_deposit','20'),
        ('min_withdraw','50'),
        ('backup_token',''),
        ('backup_chat_id',''),
        ('backup_freq','off'),
        ('backup_time','03:00'),
    ]
    for k,v in defaults:
        c.execute("INSERT OR IGNORE INTO settings (key,value) VALUES (?,?)", (k,v))
    # Default platforms
    plats = [('Facebook','F','#1877f2'),('Instagram','I','#e1306c'),('Telegram','T','#229ed9'),('WhatsApp','W','#25d366'),('Gmail','G','#ea4335'),('TikTok','✦','#ff004f')]
    for name,icon,color in plats:
        c.execute("INSERT OR IGNORE INTO platforms (name,icon,color) VALUES (?,?,?)", (name,icon,color))
    # Default ranges
    rngs = [('🇲🇪','Montenegro','382'),('🇬🇳','Guinea','224'),('🇧🇯','Benin','229'),('🇬🇭','Ghana','233'),('🇷🇸','Serbia','381')]
    for flag,cname,code in rngs:
        c.execute("INSERT OR IGNORE INTO ranges (flag,country_name,range_code) VALUES (?,?,?)", (flag,cname,code))
    # Default menu
    menus = [('dashboard','Dashboard',1,1),('get-number','Get Number',1,2),('live-sms','Live SMS',1,3),('shop','Shop',1,4),('withdraw','Withdraw',1,5),('watch-video','Watch Video',1,6),('profile','Profile',1,7)]
    for key,label,vis,order in menus:
        c.execute("INSERT OR IGNORE INTO menu_items (key,label,visible,sort_order) VALUES (?,?,?,?)", (key,label,vis,order))
    # Default payment methods
    methods = [('Bikash','01987860615'),('Nagad','01987860615'),('Rocket','01987860615')]
    for name,num in methods:
        c.execute("INSERT OR IGNORE INTO payment_methods (name,number) VALUES (?,?)", (name,num))
    # Default shop
    c.execute("INSERT OR IGNORE INTO shop_categories (name,emoji) VALUES ('Mail','📧')")
    c.execute("INSERT OR IGNORE INTO shop_categories (name,emoji) VALUES ('Social','🌐')")
    # Admin user
    pw = hashlib.sha256("admin123".encode()).hexdigest()
    c.execute("INSERT OR IGNORE INTO users (username,contact,password,status,is_admin) VALUES ('Admin','admin@cyberglow.com',?,?,1)", (pw,'active'))
    conn.commit()
    conn.close()

init_db()

# ══ AUTH ══
def make_token(user_id, is_admin=False):
    payload = {"user_id": user_id, "is_admin": is_admin, "exp": datetime.utcnow() + timedelta(days=7)}
    return jwt.encode(payload, SECRET, algorithm="HS256")

def verify_token(creds: HTTPAuthorizationCredentials = Depends(security)):
    try:
        data = jwt.decode(creds.credentials, SECRET, algorithms=["HS256"])
        return data
    except:
        raise HTTPException(status_code=401, detail="Invalid token")

def admin_required(token=Depends(verify_token)):
    if not token.get("is_admin"):
        raise HTTPException(status_code=403, detail="Admin only")
    return token

def get_setting(key):
    conn = get_db()
    row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    conn.close()
    return row["value"] if row else None

# ══ MODELS ══
class RegisterModel(BaseModel):
    username: str
    contact: str
    password: str

class LoginModel(BaseModel):
    contact: str
    password: str

class DepositModel(BaseModel):
    method: str
    amount: float
    trx_id: str

class WithdrawModel(BaseModel):
    method: str
    number: str
    amount: float

class BroadcastModel(BaseModel):
    message: str
    target: str = "all"

class SettingsModel(BaseModel):
    key: str
    value: str

class BalanceModel(BaseModel):
    user_id: int
    otp_balance: Optional[float] = None
    shop_balance: Optional[float] = None

class LiveSmsModel(BaseModel):
    number: str
    otp_code: str
    platform: str
    range_code: str
    carrier: str
    country: str
    full_msg: str

# ══ WebSocket Manager ══
class WsManager:
    def __init__(self):
        self.live_sms: List[WebSocket] = []
        self.user_otps: dict = {}

    async def connect_live(self, ws: WebSocket):
        await ws.accept()
        self.live_sms.append(ws)

    async def connect_user(self, ws: WebSocket, user_id: int):
        await ws.accept()
        self.user_otps.setdefault(user_id, []).append(ws)

    def disconnect_live(self, ws: WebSocket):
        if ws in self.live_sms: self.live_sms.remove(ws)

    def disconnect_user(self, ws: WebSocket, user_id: int):
        if user_id in self.user_otps:
            self.user_otps[user_id] = [w for w in self.user_otps[user_id] if w != ws]

    async def broadcast_live(self, data: dict):
        dead = []
        for ws in self.live_sms:
            try: await ws.send_json(data)
            except: dead.append(ws)
        for ws in dead: self.live_sms.remove(ws)

    async def send_user_otp(self, user_id: int, data: dict):
        if user_id not in self.user_otps: return
        dead = []
        for ws in self.user_otps[user_id]:
            try: await ws.send_json(data)
            except: dead.append(ws)
        for ws in dead: self.user_otps[user_id].remove(ws)

ws_manager = WsManager()

# ════════════════════════════════════
# AUTH ROUTES
# ════════════════════════════════════
@app.post("/api/register")
def register(data: RegisterModel):
    conn = get_db()
    existing = conn.execute("SELECT id FROM users WHERE contact=?", (data.contact,)).fetchone()
    if existing:
        conn.close()
        raise HTTPException(400, "Contact already registered")
    pw = hashlib.sha256(data.password.encode()).hexdigest()
    conn.execute("INSERT INTO users (username,contact,password) VALUES (?,?,?)", (data.username, data.contact, pw))
    conn.commit()
    conn.close()
    return {"message": "Registration successful. Admin approval pending."}

@app.post("/api/login")
def login(data: LoginModel):
    conn = get_db()
    pw = hashlib.sha256(data.password.encode()).hexdigest()
    user = conn.execute("SELECT * FROM users WHERE contact=? AND password=?", (data.contact, pw)).fetchone()
    conn.close()
    if not user:
        raise HTTPException(401, "Invalid credentials")
    if user["status"] == "pending":
        raise HTTPException(403, "Account pending admin approval")
    if user["status"] == "banned":
        raise HTTPException(403, "Account banned")
    token = make_token(user["id"], bool(user["is_admin"]))
    return {
        "token": token,
        "user": {"id": user["id"], "username": user["username"], "contact": user["contact"],
                 "is_admin": bool(user["is_admin"]), "status": user["status"],
                 "otp_balance": user["otp_balance"], "shop_balance": user["shop_balance"]}
    }

# ════════════════════════════════════
# USER ROUTES
# ════════════════════════════════════
@app.get("/api/me")
def get_me(token=Depends(verify_token)):
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE id=?", (token["user_id"],)).fetchone()
    conn.close()
    if not user: raise HTTPException(404, "User not found")
    return {"id": user["id"], "username": user["username"], "contact": user["contact"],
            "otp_balance": user["otp_balance"], "shop_balance": user["shop_balance"],
            "total_otp": user["total_otp"], "total_earned": user["total_earned"],
            "created_at": user["created_at"]}

@app.post("/api/change-password")
def change_password(data: dict, token=Depends(verify_token)):
    conn = get_db()
    old_pw = hashlib.sha256(data["current"].encode()).hexdigest()
    user = conn.execute("SELECT * FROM users WHERE id=? AND password=?", (token["user_id"], old_pw)).fetchone()
    if not user:
        conn.close()
        raise HTTPException(400, "Current password wrong")
    new_pw = hashlib.sha256(data["new"].encode()).hexdigest()
    conn.execute("UPDATE users SET password=? WHERE id=?", (new_pw, token["user_id"]))
    conn.commit()
    conn.close()
    return {"message": "Password changed"}

# ════════════════════════════════════
# PLATFORM & RANGE STATS
# ════════════════════════════════════
@app.get("/api/platform-stats")
def platform_stats():
    conn = get_db()
    plats = conn.execute("SELECT p.*, GROUP_CONCAT(r.range_code) as ranges FROM platforms p LEFT JOIN platform_ranges pr ON p.id=pr.platform_id LEFT JOIN ranges r ON r.id=pr.range_id WHERE p.active=1 GROUP BY p.id ORDER BY p.otp_count DESC").fetchall()
    conn.close()
    return [{"id":p["id"],"name":p["name"],"icon":p["icon"],"color":p["color"],"otpCount":p["otp_count"],"ranges":p["ranges"].split(",") if p["ranges"] else []} for p in plats]

@app.get("/api/ranges")
def get_ranges():
    conn = get_db()
    rows = conn.execute("SELECT * FROM ranges WHERE active=1 ORDER BY otp_count DESC").fetchall()
    conn.close()
    return [{"id":r["id"],"flag":r["flag"],"name":r["country_name"],"code":r["range_code"],"otpCount":r["otp_count"]} for r in rows]

# ════════════════════════════════════
# GET NUMBER
# ════════════════════════════════════
@app.post("/api/get-number")
def get_number(data: dict, token=Depends(verify_token)):
    range_code = data.get("range")
    platform = data.get("platform")
    if not range_code:
        raise HTTPException(400, "Range required")
    conn = get_db()
    # Generate number
    import random
    suffix = random.randint(1000000, 9999999)
    number = f"{range_code}{suffix}"
    expires_at = (datetime.utcnow() + timedelta(seconds=620)).isoformat()
    conn.execute("INSERT INTO active_numbers (user_id,number,platform,range_code,expires_at) VALUES (?,?,?,?,?)",
                 (token["user_id"], number, platform, range_code, expires_at))
    conn.commit()
    conn.close()
    return {"number": number, "expires_at": expires_at, "expiry_seconds": 620}

@app.get("/api/my-otps/{number}")
def get_my_otps(number: str, token=Depends(verify_token)):
    conn = get_db()
    # Verify this number belongs to user
    num_row = conn.execute("SELECT * FROM active_numbers WHERE user_id=? AND number=?", (token["user_id"], number)).fetchone()
    if not num_row:
        conn.close()
        raise HTTPException(403, "Not your number")
    otps = conn.execute("SELECT * FROM otps WHERE number=? ORDER BY created_at DESC", (number,)).fetchall()
    conn.close()
    return [{"id":o["id"],"otp_code":o["otp_code"],"platform":o["platform"],"full_msg":o["full_msg"],
             "is_first":bool(o["is_first"]),"reward_amount":o["reward_amount"],"created_at":o["created_at"]} for o in otps]

# ════════════════════════════════════
# LIVE SMS (range group OTP incoming)
# ════════════════════════════════════
@app.post("/api/live-sms/push")
async def push_live_sms(data: LiveSmsModel, token=Depends(admin_required)):
    conn = get_db()
    # Save to live_sms table
    conn.execute("INSERT INTO live_sms (number,otp_code,platform,range_code,carrier,country,full_msg) VALUES (?,?,?,?,?,?,?)",
                 (data.number, data.otp_code, data.platform, data.range_code, data.carrier, data.country, data.full_msg))
    # Update platform otp_count
    conn.execute("UPDATE platforms SET otp_count=otp_count+1 WHERE name=?", (data.platform,))
    conn.execute("UPDATE ranges SET otp_count=otp_count+1 WHERE range_code=?", (data.range_code,))

    # Check if this number belongs to any active user → reward
    num_row = conn.execute("SELECT * FROM active_numbers WHERE number=? AND expires_at > datetime('now')", (data.number,)).fetchone()
    reward_given = False
    if num_row:
        user_id = num_row["user_id"]
        is_first = not bool(num_row["credited"])
        reward = 0.0
        if is_first:
            reward_type = conn.execute("SELECT value FROM settings WHERE key='reward_type'").fetchone()["value"]
            if reward_type == "fixed":
                amt = conn.execute("SELECT value FROM settings WHERE key='fixed_reward'").fetchone()["value"]
                reward = float(amt)
            elif reward_type == "platform":
                row = conn.execute("SELECT value FROM settings WHERE key=?", (f"reward_plat_{data.platform}",)).fetchone()
                reward = float(row["value"]) if row else 5.0
            elif reward_type == "range":
                row = conn.execute("SELECT value FROM settings WHERE key=?", (f"reward_range_{data.range_code}",)).fetchone()
                reward = float(row["value"]) if row else 5.0
            conn.execute("UPDATE active_numbers SET credited=1 WHERE id=?", (num_row["id"],))
            conn.execute("UPDATE users SET otp_balance=otp_balance+?, total_otp=total_otp+1, total_earned=total_earned+? WHERE id=?", (reward, reward, user_id))
            reward_given = True

        # Save OTP per user
        conn.execute("INSERT INTO otps (number,otp_code,platform,range_code,carrier,country,full_msg,user_id,is_first,reward_amount) VALUES (?,?,?,?,?,?,?,?,?,?)",
                     (data.number, data.otp_code, data.platform, data.range_code, data.carrier, data.country, data.full_msg, user_id, 1 if is_first else 0, reward))

        # Send via WebSocket to the specific user
        now = datetime.utcnow().strftime("%H:%M")
        await ws_manager.send_user_otp(user_id, {
            "number": data.number, "otp_code": data.otp_code, "platform": data.platform,
            "full_msg": data.full_msg, "is_first": is_first, "reward": reward, "time": now
        })

    conn.commit()
    # Broadcast to live-sms page
    now = datetime.utcnow().strftime("%H:%M")
    await ws_manager.broadcast_live({
        "number": data.number, "otp_code": data.otp_code, "platform": data.platform,
        "range_code": data.range_code, "carrier": data.carrier, "country": data.country,
        "full_msg": data.full_msg, "time": now
    })
    conn.close()
    return {"message": "OTP processed", "reward_given": reward_given}

@app.get("/api/live-sms/recent")
def live_sms_recent(limit: int = 50, token=Depends(verify_token)):
    conn = get_db()
    rows = conn.execute("SELECT * FROM live_sms ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
    conn.close()
    return [{"id":r["id"],"number":r["number"],"otp_code":r["otp_code"],"platform":r["platform"],
             "range_code":r["range_code"],"carrier":r["carrier"],"country":r["country"],
             "full_msg":r["full_msg"],"created_at":r["created_at"]} for r in rows]

# ════════════════════════════════════
# WEBSOCKETS
# ════════════════════════════════════
@app.websocket("/ws/live-sms")
async def ws_live_sms(websocket: WebSocket):
    await ws_manager.connect_live(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect_live(websocket)

@app.websocket("/ws/my-otp/{user_id}")
async def ws_my_otp(websocket: WebSocket, user_id: int):
    await ws_manager.connect_user(websocket, user_id)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect_user(websocket, user_id)

# ════════════════════════════════════
# DEPOSIT
# ════════════════════════════════════
@app.post("/api/deposit")
def create_deposit(data: DepositModel, token=Depends(verify_token)):
    conn = get_db()
    min_dep = float(get_setting("min_deposit") or 20)
    if data.amount < min_dep:
        conn.close()
        raise HTTPException(400, f"Minimum deposit: ৳{min_dep}")
    conn.execute("INSERT INTO deposits (user_id,method,amount,trx_id) VALUES (?,?,?,?)",
                 (token["user_id"], data.method, data.amount, data.trx_id))
    conn.commit()
    conn.close()
    return {"message": "Deposit request submitted"}

@app.get("/api/deposit/history")
def deposit_history(token=Depends(verify_token)):
    conn = get_db()
    rows = conn.execute("SELECT * FROM deposits WHERE user_id=? ORDER BY created_at DESC", (token["user_id"],)).fetchall()
    conn.close()
    return [{"id":r["id"],"method":r["method"],"amount":r["amount"],"trx_id":r["trx_id"],"status":r["status"],"created_at":r["created_at"]} for r in rows]

# ════════════════════════════════════
# WITHDRAW
# ════════════════════════════════════
@app.post("/api/withdraw")
def create_withdraw(data: WithdrawModel, token=Depends(verify_token)):
    conn = get_db()
    min_wd = float(get_setting("min_withdraw") or 50)
    if data.amount < min_wd:
        conn.close()
        raise HTTPException(400, f"Minimum withdraw: ৳{min_wd}")
    user = conn.execute("SELECT * FROM users WHERE id=?", (token["user_id"],)).fetchone()
    if user["otp_balance"] < data.amount:
        conn.close()
        raise HTTPException(400, "Insufficient OTP balance")
    pending = conn.execute("SELECT id FROM withdraws WHERE user_id=? AND status='pending'", (token["user_id"],)).fetchone()
    if pending:
        conn.close()
        raise HTTPException(400, "Pending withdraw exists")
    conn.execute("INSERT INTO withdraws (user_id,method,number,amount) VALUES (?,?,?,?)",
                 (token["user_id"], data.method, data.number, data.amount))
    conn.commit()
    conn.close()
    return {"message": "Withdraw request submitted"}

@app.get("/api/withdraw/history")
def withdraw_history(token=Depends(verify_token)):
    conn = get_db()
    rows = conn.execute("SELECT * FROM withdraws WHERE user_id=? ORDER BY created_at DESC", (token["user_id"],)).fetchall()
    conn.close()
    return [{"id":r["id"],"method":r["method"],"number":r["number"],"amount":r["amount"],"status":r["status"],"created_at":r["created_at"]} for r in rows]

# ════════════════════════════════════
# SHOP
# ════════════════════════════════════
@app.get("/api/shop/categories")
def shop_categories(token=Depends(verify_token)):
    conn = get_db()
    cats = conn.execute("SELECT * FROM shop_categories").fetchall()
    result = []
    for cat in cats:
        prods = conn.execute("SELECT * FROM shop_products WHERE category_id=? AND active=1", (cat["id"],)).fetchall()
        result.append({"id":cat["id"],"name":cat["name"],"emoji":cat["emoji"],
                       "products":[{"id":p["id"],"name":p["name"],"price":p["price"],"stock":p["stock"]} for p in prods]})
    conn.close()
    return result

@app.post("/api/shop/buy")
def shop_buy(data: dict, token=Depends(verify_token)):
    conn = get_db()
    product_id = data.get("product_id")
    qty = data.get("quantity", 1)
    prod = conn.execute("SELECT * FROM shop_products WHERE id=? AND active=1", (product_id,)).fetchone()
    if not prod:
        conn.close()
        raise HTTPException(404, "Product not found")
    if prod["stock"] < qty:
        conn.close()
        raise HTTPException(400, "Insufficient stock")
    total = prod["price"] * qty
    user = conn.execute("SELECT * FROM users WHERE id=?", (token["user_id"],)).fetchone()
    if user["shop_balance"] < total:
        conn.close()
        raise HTTPException(400, "Insufficient shop balance")
    conn.execute("UPDATE users SET shop_balance=shop_balance-? WHERE id=?", (total, token["user_id"]))
    conn.execute("UPDATE shop_products SET stock=stock-? WHERE id=?", (qty, product_id))
    conn.execute("INSERT INTO shop_orders (user_id,product_id,quantity,total_price) VALUES (?,?,?,?)",
                 (token["user_id"], product_id, qty, total))
    conn.commit()
    conn.close()
    return {"message": f"{qty}টি {prod['name']} কেনা হয়েছে!", "total": total}

@app.get("/api/shop/orders")
def shop_orders(token=Depends(verify_token)):
    conn = get_db()
    rows = conn.execute("""SELECT o.*,p.name as product_name FROM shop_orders o
                          JOIN shop_products p ON o.product_id=p.id
                          WHERE o.user_id=? ORDER BY o.created_at DESC""", (token["user_id"],)).fetchall()
    conn.close()
    return [{"id":r["id"],"product":r["product_name"],"quantity":r["quantity"],"total":r["total_price"],"created_at":r["created_at"]} for r in rows]

# ════════════════════════════════════
# GENERAL SETTINGS (public)
# ════════════════════════════════════
@app.get("/api/settings/public")
def public_settings():
    conn = get_db()
    keys = ["site_name","support_link","welcome_msg","min_deposit","min_withdraw"]
    result = {}
    for k in keys:
        row = conn.execute("SELECT value FROM settings WHERE key=?", (k,)).fetchone()
        if row: result[k] = row["value"]
    menu = conn.execute("SELECT * FROM menu_items WHERE visible=1 ORDER BY sort_order").fetchall()
    result["menu"] = [{"key":m["key"],"label":m["label"]} for m in menu]
    pay = conn.execute("SELECT * FROM payment_methods WHERE active=1").fetchall()
    result["payment_methods"] = [{"name":p["name"],"number":p["number"]} for p in pay]
    videos = conn.execute("SELECT * FROM videos WHERE active=1 ORDER BY id DESC").fetchall()
    result["videos"] = [{"id":v["id"],"title":v["title"],"link":v["link"],"emoji":v["emoji"]} for v in videos]
    conn.close()
    return result

# ════════════════════════════════════
# ADMIN ROUTES
# ════════════════════════════════════
@app.get("/api/admin/users")
def admin_users(status: str = "", search: str = "", token=Depends(admin_required)):
    conn = get_db()
    q = "SELECT * FROM users WHERE 1=1"
    params = []
    if status: q += " AND status=?"; params.append(status)
    if search: q += " AND (username LIKE ? OR contact LIKE ?)"; params += [f"%{search}%", f"%{search}%"]
    rows = conn.execute(q, params).fetchall()
    conn.close()
    return [{"id":u["id"],"username":u["username"],"contact":u["contact"],"status":u["status"],
             "is_admin":bool(u["is_admin"]),"otp_balance":u["otp_balance"],"shop_balance":u["shop_balance"],
             "total_otp":u["total_otp"],"total_earned":u["total_earned"],"created_at":u["created_at"]} for u in rows]

@app.patch("/api/admin/users/{user_id}/status")
def update_user_status(user_id: int, data: dict, token=Depends(admin_required)):
    status = data.get("status")
    if status not in ["active","banned","pending"]:
        raise HTTPException(400, "Invalid status")
    conn = get_db()
    conn.execute("UPDATE users SET status=? WHERE id=?", (status, user_id))
    conn.commit()
    conn.close()
    return {"message": f"User status → {status}"}

@app.patch("/api/admin/users/{user_id}/balance")
def update_user_balance(user_id: int, data: dict, token=Depends(admin_required)):
    conn = get_db()
    if "otp_balance" in data:
        conn.execute("UPDATE users SET otp_balance=? WHERE id=?", (data["otp_balance"], user_id))
    if "shop_balance" in data:
        conn.execute("UPDATE users SET shop_balance=? WHERE id=?", (data["shop_balance"], user_id))
    conn.commit()
    conn.close()
    return {"message": "Balance updated"}

@app.delete("/api/admin/users/{user_id}")
def delete_user(user_id: int, token=Depends(admin_required)):
    conn = get_db()
    conn.execute("DELETE FROM users WHERE id=?", (user_id,))
    conn.commit()
    conn.close()
    return {"message": "User deleted"}

@app.get("/api/admin/deposits")
def admin_deposits(status: str = "", token=Depends(admin_required)):
    conn = get_db()
    q = "SELECT d.*,u.username,u.contact FROM deposits d JOIN users u ON d.user_id=u.id WHERE 1=1"
    params = []
    if status: q += " AND d.status=?"; params.append(status)
    q += " ORDER BY d.created_at DESC"
    rows = conn.execute(q, params).fetchall()
    conn.close()
    return [{"id":r["id"],"user":r["username"],"contact":r["contact"],"method":r["method"],
             "amount":r["amount"],"trx_id":r["trx_id"],"status":r["status"],"created_at":r["created_at"]} for r in rows]

@app.patch("/api/admin/deposits/{dep_id}")
def update_deposit(dep_id: int, data: dict, token=Depends(admin_required)):
    action = data.get("action")
    conn = get_db()
    dep = conn.execute("SELECT * FROM deposits WHERE id=?", (dep_id,)).fetchone()
    if not dep: conn.close(); raise HTTPException(404, "Not found")
    if action == "approve" and dep["status"] == "pending":
        conn.execute("UPDATE deposits SET status='approved' WHERE id=?", (dep_id,))
        conn.execute("UPDATE users SET shop_balance=shop_balance+? WHERE id=?", (dep["amount"], dep["user_id"]))
        conn.commit(); conn.close()
        return {"message": "Deposit approved, balance added"}
    elif action == "reject":
        conn.execute("UPDATE deposits SET status='rejected' WHERE id=?", (dep_id,))
        conn.commit(); conn.close()
        return {"message": "Deposit rejected"}
    conn.close()
    raise HTTPException(400, "Invalid action")

@app.get("/api/admin/withdraws")
def admin_withdraws(status: str = "", token=Depends(admin_required)):
    conn = get_db()
    q = "SELECT w.*,u.username,u.contact FROM withdraws w JOIN users u ON w.user_id=u.id WHERE 1=1"
    params = []
    if status: q += " AND w.status=?"; params.append(status)
    q += " ORDER BY w.created_at DESC"
    rows = conn.execute(q, params).fetchall()
    conn.close()
    return [{"id":r["id"],"user":r["username"],"contact":r["contact"],"method":r["method"],
             "number":r["number"],"amount":r["amount"],"status":r["status"],"created_at":r["created_at"]} for r in rows]

@app.patch("/api/admin/withdraws/{wd_id}")
def update_withdraw(wd_id: int, data: dict, token=Depends(admin_required)):
    action = data.get("action")
    conn = get_db()
    wd = conn.execute("SELECT * FROM withdraws WHERE id=?", (wd_id,)).fetchone()
    if not wd: conn.close(); raise HTTPException(404, "Not found")
    if action == "approve" and wd["status"] == "pending":
        conn.execute("UPDATE withdraws SET status='done' WHERE id=?", (wd_id,))
        conn.execute("UPDATE users SET otp_balance=otp_balance-? WHERE id=?", (wd["amount"], wd["user_id"]))
        conn.commit(); conn.close()
        return {"message": "Withdraw approved, balance deducted"}
    elif action == "cancel" and wd["status"] == "pending":
        conn.execute("UPDATE withdraws SET status='cancelled' WHERE id=?", (wd_id,))
        conn.commit(); conn.close()
        return {"message": "Withdraw cancelled, balance kept"}
    conn.close()
    raise HTTPException(400, "Invalid action")

@app.post("/api/admin/settings")
def save_setting(data: SettingsModel, token=Depends(admin_required)):
    conn = get_db()
    conn.execute("INSERT OR REPLACE INTO settings (key,value) VALUES (?,?)", (data.key, data.value))
    conn.commit()
    conn.close()
    return {"message": "Setting saved"}

@app.get("/api/admin/stats")
def admin_stats(token=Depends(admin_required)):
    conn = get_db()
    total_users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    pending_users = conn.execute("SELECT COUNT(*) FROM users WHERE status='pending'").fetchone()[0]
    total_deposit = conn.execute("SELECT COALESCE(SUM(amount),0) FROM deposits WHERE status='approved'").fetchone()[0]
    total_withdraw = conn.execute("SELECT COALESCE(SUM(amount),0) FROM withdraws WHERE status='done'").fetchone()[0]
    total_otp = conn.execute("SELECT COUNT(*) FROM live_sms").fetchone()[0]
    pending_dep = conn.execute("SELECT COUNT(*) FROM deposits WHERE status='pending'").fetchone()[0]
    pending_wd = conn.execute("SELECT COUNT(*) FROM withdraws WHERE status='pending'").fetchone()[0]
    total_orders = conn.execute("SELECT COUNT(*) FROM shop_orders").fetchone()[0]
    conn.close()
    return {"total_users":total_users,"pending_users":pending_users,"total_deposit":total_deposit,
            "total_withdraw":total_withdraw,"total_otp":total_otp,"pending_deposits":pending_dep,
            "pending_withdraws":pending_wd,"total_orders":total_orders}

@app.post("/api/admin/broadcast")
def broadcast_msg(data: BroadcastModel, token=Depends(admin_required)):
    conn = get_db()
    if data.target == "active":
        count = conn.execute("SELECT COUNT(*) FROM users WHERE status='active'").fetchone()[0]
    else:
        count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    conn.execute("INSERT INTO broadcast_log (message,sent_to) VALUES (?,?)", (data.message, count))
    conn.commit()
    conn.close()
    return {"message": f"Broadcast sent to {count} users"}

@app.post("/api/admin/backup")
def manual_backup(token=Depends(admin_required)):
    import shutil, requests as req
    backup_token = get_setting("backup_token")
    chat_id = get_setting("backup_chat_id")
    if not backup_token or not chat_id:
        raise HTTPException(400, "Backup token/chat_id not set")
    backup_file = f"backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
    shutil.copy(DB, backup_file)
    try:
        with open(backup_file, "rb") as f:
            res = req.post(f"https://api.telegram.org/bot{backup_token}/sendDocument",
                          data={"chat_id": chat_id, "caption": f"🗄️ CyberGlow DB Backup\n{datetime.now().strftime('%Y-%m-%d %H:%M')}"},
                          files={"document": f})
        os.remove(backup_file)
        return {"message": "Backup sent to Telegram"}
    except Exception as e:
        os.remove(backup_file)
        raise HTTPException(500, f"Backup failed: {str(e)}")

# Platform/Range/Video/Menu/Payment admin routes
@app.post("/api/admin/platforms")
def add_platform(data: dict, token=Depends(admin_required)):
    conn = get_db()
    conn.execute("INSERT OR IGNORE INTO platforms (name,icon,color) VALUES (?,?,?)", (data["name"],data.get("icon","?"),data.get("color","#ffffff")))
    conn.commit(); conn.close()
    return {"message": "Platform added"}

@app.delete("/api/admin/platforms/{pid}")
def del_platform(pid: int, token=Depends(admin_required)):
    conn = get_db()
    conn.execute("UPDATE platforms SET active=0 WHERE id=?", (pid,))
    conn.commit(); conn.close()
    return {"message": "Platform removed"}

@app.post("/api/admin/ranges")
def add_range(data: dict, token=Depends(admin_required)):
    conn = get_db()
    conn.execute("INSERT OR IGNORE INTO ranges (flag,country_name,range_code) VALUES (?,?,?)", (data.get("flag","🌍"),data["name"],data["code"]))
    conn.commit(); conn.close()
    return {"message": "Range added"}

@app.delete("/api/admin/ranges/{rid}")
def del_range(rid: int, token=Depends(admin_required)):
    conn = get_db()
    conn.execute("UPDATE ranges SET active=0 WHERE id=?", (rid,))
    conn.commit(); conn.close()
    return {"message": "Range removed"}

@app.post("/api/admin/videos")
def add_video(data: dict, token=Depends(admin_required)):
    conn = get_db()
    conn.execute("INSERT INTO videos (title,link,emoji) VALUES (?,?,?)", (data["title"],data["link"],data.get("emoji","🎬")))
    conn.commit(); conn.close()
    return {"message": "Video added"}

@app.delete("/api/admin/videos/{vid}")
def del_video(vid: int, token=Depends(admin_required)):
    conn = get_db()
    conn.execute("UPDATE videos SET active=0 WHERE id=?", (vid,))
    conn.commit(); conn.close()
    return {"message": "Video removed"}

@app.post("/api/admin/menu")
def save_menu(data: dict, token=Depends(admin_required)):
    conn = get_db()
    for item in data.get("items", []):
        conn.execute("UPDATE menu_items SET label=?,visible=?,sort_order=? WHERE key=?",
                     (item["label"],1 if item["visible"] else 0, item.get("order",0), item["key"]))
    conn.commit(); conn.close()
    return {"message": "Menu saved"}

@app.post("/api/admin/payment-methods")
def add_payment(data: dict, token=Depends(admin_required)):
    conn = get_db()
    conn.execute("INSERT INTO payment_methods (name,number) VALUES (?,?)", (data["name"],data["number"]))
    conn.commit(); conn.close()
    return {"message": "Payment method added"}

@app.delete("/api/admin/payment-methods/{pid}")
def del_payment(pid: int, token=Depends(admin_required)):
    conn = get_db()
    conn.execute("UPDATE payment_methods SET active=0 WHERE id=?", (pid,))
    conn.commit(); conn.close()
    return {"message": "Payment method removed"}

@app.post("/api/admin/shop/categories")
def add_category(data: dict, token=Depends(admin_required)):
    conn = get_db()
    conn.execute("INSERT OR IGNORE INTO shop_categories (name,emoji) VALUES (?,?)", (data["name"],data.get("emoji","📦")))
    conn.commit(); conn.close()
    return {"message": "Category added"}

@app.post("/api/admin/shop/products")
def add_product(data: dict, token=Depends(admin_required)):
    conn = get_db()
    conn.execute("INSERT INTO shop_products (name,category_id,price,stock) VALUES (?,?,?,?)",
                 (data["name"],data["category_id"],data["price"],data.get("stock",0)))
    conn.commit(); conn.close()
    return {"message": "Product added"}

@app.patch("/api/admin/shop/products/{pid}/stock")
def update_stock(pid: int, data: dict, token=Depends(admin_required)):
    conn = get_db()
    conn.execute("UPDATE shop_products SET stock=? WHERE id=?", (data["stock"], pid))
    conn.commit(); conn.close()
    return {"message": "Stock updated"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
