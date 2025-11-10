"""
Webhook server ishga tushirish skripti
Bu skript botni webhook usulida ishlatadi
"""
import os
import sys
import logging
from waitress import serve
from channel_movie_bot_webhook import app, init_bot

# Log fayl yaratish
LOG_DIR = "logs"
if not os.path.exists(LOG_DIR):
    os.makedirs(LOG_DIR)

LOG_FILE = os.path.join(LOG_DIR, "webhook_server.log")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE, encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

def main():
    """Webhook server ishga tushirish"""
    print("=" * 60)
    print("🌐 Telegram Bot Webhook Server")
    print("=" * 60)
    print(f"📁 Log fayl: {LOG_FILE}")
    print("=" * 60)
    
    # Botni ishga tushirish
    if not init_bot():
        print("❌ Botni ishga tushirishda xatolik!")
        logger.error("Bot initialization failed")
        sys.exit(1)
    
    # Server sozlamalari
    PORT = int(os.getenv('PORT', 5000))
    HOST = os.getenv('HOST', '0.0.0.0')
    
    print(f"\n🚀 Server ishga tushmoqda...")
    print(f"📍 Port: {PORT}")
    print(f"🌍 Host: {HOST}")
    print("\n📋 Webhook o'rnatish uchun:")
    print(f"   https://yourdomain.com/set_webhook?url=https://yourdomain.com/webhook")
    print("\n📋 Webhook ma'lumotlarini ko'rish:")
    print(f"   https://yourdomain.com/webhook_info")
    print("\n⏹️  To'xtatish uchun: Ctrl+C")
    print("=" * 60)
    
    logger.info(f"Starting webhook server on {HOST}:{PORT}")
    
    # Waitress server ishga tushirish (production uchun)
    try:
        serve(app, host=HOST, port=PORT, threads=4)
    except KeyboardInterrupt:
        print("\n\n🛑 Server to'xtatilmoqda...")
        logger.info("Server stopped by user")
        print("👋 Xayr!")
    except Exception as e:
        print(f"\n❌ Server xatolik: {e}")
        logger.error(f"Server error: {e}", exc_info=True)
        sys.exit(1)

if __name__ == '__main__':
    main()

