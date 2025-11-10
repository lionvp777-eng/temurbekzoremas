# Git Terminal Buyruqlari orqali Kod Yuklash

## ⚠️ Avval Git O'rnatish Kerak!

### 1️⃣ Git O'rnatish

1. **Git yuklab oling:**
   - https://git-scm.com/download/win ga kiring
   - "Download for Windows" tugmasini bosing
   - Git'ni yuklab oling va o'rnating

2. **O'rnatishdan keyin terminalni qayta oching** (PowerShell yoki CMD)

### 2️⃣ Terminal Buyruqlari

Bot papkasida (PowerShell yoki CMD) quyidagi buyruqlarni bajaring:

```bash
# 1. Git repository yaratish
git init

# 2. .gitignore yaratish
echo logs/ > .gitignore
echo __pycache__/ >> .gitignore
echo *.pyc >> .gitignore
echo .env >> .gitignore

# 3. Fayllarni qo'shish
git add .

# 4. Commit qilish
git commit -m "Telegram bot webhook versiyasi"

# 5. GitHub repository'ga ulash
git remote add origin https://github.com/lionvp777-eng/teo2008.git

# 6. Branch nomini o'zgartirish
git branch -M main

# 7. GitHub'ga yuklash
git push -u origin main
```

**⚠️ Eslatma:** 
- `lionvp777-eng` - sizning GitHub username'ingiz
- `teo2008` - siz yaratgan repository nomi

### 3️⃣ GitHub Authentication

Agar `git push` xatolik bersa, GitHub token kerak bo'lishi mumkin:

1. **GitHub'ga kiring:** https://github.com
2. **Settings → Developer settings → Personal access tokens → Tokens (classic)**
3. **"Generate new token" tugmasini bosing**
4. **Token yaratish:**
   - Note: "Bot upload"
   - Expiration: 90 days (yoki istalgan)
   - Scopes: `repo` ni tanlang
   - **"Generate token" tugmasini bosing**
5. **Token'ni nusxalang** (bir marta ko'rsatiladi!)
6. **Terminalda:**
   ```bash
   git push -u origin main
   ```
   - Username: `lionvp777-eng`
   - Password: **Token'ni yozing** (parol emas!)

---

## ✅ Keyingi Qadam: Railway.app'ga Joylash

Kod GitHub'ga yuklangandan keyin:

1. **Railway.app'ga kiring:** https://railway.app
2. **"Login" tugmasini bosing**
3. **GitHub bilan ulash**
4. **"New Project" tugmasini bosing**
5. **"Deploy from GitHub repo" tanlang**
6. **Repository'ni tanlang** (`teo2008`)
7. **Environment variables qo'shing:**
   - `BOT_TOKEN` = sizning bot token
   - `CHANNEL_USERNAME` = kanal username
   - `ADMIN_USER_ID` = admin ID (ixtiyoriy)
   - `PORT` = 5000
8. **Start command sozlang:**
   ```
   python run_webhook_server.py
   ```
9. **Domain oling va webhook o'rnating:**
   ```
   https://your-project.up.railway.app/set_webhook?url=https://your-project.up.railway.app/webhook
   ```


