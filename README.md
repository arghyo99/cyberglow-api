# CyberGlow Backend API

## Deploy on Render.com (Free)

### Step 1: GitHub এ push করো
```bash
cd backend
git init
git add .
git commit -m "CyberGlow API"
git remote add origin https://github.com/YOUR_USERNAME/cyberglow-api.git
git push -u origin main
```

### Step 2: Render.com এ deploy
1. render.com → New → Web Service
2. GitHub repo connect করো
3. Settings:
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn main:app --host 0.0.0.0 --port $PORT`
   - **Environment:** Python 3

### Step 3: Frontend এ API URL set করো
প্রতিটা HTML file এ এই line আছে:
```js
const API_URL = 'https://YOUR-APP.onrender.com';
const WS_URL = 'wss://YOUR-APP.onrender.com';
```
এখানে তোমার Render URL বসাও।

---

## API Endpoints

### Auth
- POST `/api/register` — নতুন account
- POST `/api/login` — login → JWT token

### User
- GET `/api/me` — profile
- POST `/api/change-password`
- GET `/api/platform-stats` — platform OTP stats (sorted)
- GET `/api/ranges` — country list
- POST `/api/get-number` — number নেওয়া
- GET `/api/my-otps/{number}` — নিজের OTP
- GET `/api/live-sms/recent` — recent live SMS

### Shop
- GET `/api/shop/categories`
- POST `/api/shop/buy`
- GET `/api/shop/orders`

### Deposit/Withdraw
- POST `/api/deposit`
- GET `/api/deposit/history`
- POST `/api/withdraw`
- GET `/api/withdraw/history`

### General
- GET `/api/settings/public` — site name, menu, payment numbers

### WebSocket
- `wss://YOUR-URL/ws/live-sms` — Live SMS feed
- `wss://YOUR-URL/ws/my-otp/{user_id}` — Per-user OTP

### Admin (Token লাগবে, is_admin=true)
- GET `/api/admin/users`
- PATCH `/api/admin/users/{id}/status`
- PATCH `/api/admin/users/{id}/balance`
- DELETE `/api/admin/users/{id}`
- GET `/api/admin/deposits` + PATCH approve/reject
- GET `/api/admin/withdraws` + PATCH approve/cancel
- GET `/api/admin/stats`
- POST `/api/admin/broadcast`
- POST `/api/admin/backup` — Telegram এ backup
- POST `/api/admin/settings`
- Platform/Range/Video/Menu/Payment CRUD

---

## Default Admin Login
- Email: `admin@cyberglow.com`
- Password: `admin123`
⚠️ Deploy করার পর password change করো!

---

## Live OTP Push (Range Group থেকে)
```python
import requests
requests.post('https://YOUR-URL/api/live-sms/push',
    headers={'Authorization': 'Bearer ADMIN_TOKEN'},
    json={
        "number": "38267128584",
        "otp_code": "785162",
        "platform": "FACEBOOK",
        "range_code": "382679",
        "carrier": "Telenor",
        "country": "MONTENEGRO",
        "full_msg": "<#> 785 162 es tu código Instagram."
    }
)
```
