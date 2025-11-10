# Webhook usuli bilan bot
import telebot
import requests
import json
import time
import logging
from datetime import datetime
import os
from flask import Flask, request, jsonify

INDEX_FILE = "channel_index.json"

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Flask app yaratish
app = Flask(__name__)

# Bot o'zgaruvchilari (global)
bot_instance = None
telegram_bot = None

class AdvancedChannelMovieBot:
    def __init__(self, token, channel_username, admin_user_id=None, admin_password="2008teo"):
        self.bot = telebot.TeleBot(token)
        self.channel_username = channel_username
        self.admin_user_id = admin_user_id
        self.admin_password = admin_password
        self.authenticated_users = set()
        self.user_states = {}
        self.movie_database = {}
        self.index = self.load_index()
        self.is_running = False
        
        # Setup handlers
        self.setup_handlers()
    
    def is_admin(self, user_id):
        """Check if user is admin (bot owner)"""
        if not self.admin_user_id:
            return False
        return user_id == self.admin_user_id
    
    def is_authenticated(self, user_id):
        """Check if user entered correct password"""
        return user_id in self.authenticated_users
        
    def load_index(self):
        """Load channel index from JSON file"""
        try:
            if os.path.exists(INDEX_FILE):
                with open(INDEX_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    logger.info(f"Loaded {len(data)} items from index")
                    return data
            else:
                logger.info("Index file not found, starting with empty index")
                return []
        except Exception as e:
            logger.error(f"Error loading index: {e}")
            return []
    
    def save_index(self):
        """Save channel index to JSON file"""
        try:
            with open(INDEX_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.index, f, ensure_ascii=False, indent=2)
            logger.info(f"Saved {len(self.index)} items to index")
        except Exception as e:
            logger.error(f"Error saving index: {e}")
    
    def setup_handlers(self):
        @self.bot.callback_query_handler(func=lambda call: call.data.startswith('list_page_'))
        def list_page_callback(call):
            """Handle pagination for list command"""
            try:
                page = int(call.data.split('_')[-1])
                
                if not self.index:
                    self.index = self.load_index()
                
                if not self.index:
                    self.bot.answer_callback_query(call.id, "Kinolar topilmadi")
                    return
                
                # Pagination settings
                per_page = 10
                total_movies = len(self.index)
                total_pages = (total_movies + per_page - 1) // per_page
                
                if page < 1:
                    page = 1
                if page > total_pages:
                    page = total_pages
                
                # Calculate range
                start = (page - 1) * per_page
                end = min(start + per_page, total_movies)
                
                # Build message
                movie_list = f"📽️ Kanaldagi kinolar:\n"
                movie_list += f"📊 Jami: {total_movies} ta | Sahifa: {page}/{total_pages}\n\n"
                
                for i in range(start, end):
                    item = self.index[i]
                    title = item.get("title") or item.get("caption") or "No title"
                    q = item.get("quality") or ""
                    s = item.get("size") or ""
                    
                    movie_list += f"{i+1}. {title}"
                    if s or q:
                        movie_list += f" ({s} {q})".strip()
                    movie_list += "\n"
                
                # Add navigation buttons
                keyboard = telebot.types.InlineKeyboardMarkup()
                buttons = []
                
                if page > 1:
                    buttons.append(telebot.types.InlineKeyboardButton(
                        text="◀️ Oldingi",
                        callback_data=f"list_page_{page-1}"
                    ))
                
                if page < total_pages:
                    buttons.append(telebot.types.InlineKeyboardButton(
                        text="Keyingi ▶️",
                        callback_data=f"list_page_{page+1}"
                    ))
                
                if buttons:
                    keyboard.add(*buttons)
                
                # Edit message
                self.bot.edit_message_text(
                    movie_list,
                    chat_id=call.message.chat.id,
                    message_id=call.message.message_id,
                    reply_markup=keyboard if buttons else None
                )
                self.bot.answer_callback_query(call.id)
            except Exception as e:
                logger.error(f"Error in list_page_callback: {e}")
                self.bot.answer_callback_query(call.id, "Xatolik yuz berdi")
        
        @self.bot.message_handler(commands=['start', 'help'])
        def start_command(message):
            self.start_message(message)
            
        @self.bot.message_handler(commands=['search'])
        def search_command(message):
            self.search_from_channel(message)
            
        @self.bot.message_handler(commands=['list'])
        def list_command(message):
            self.list_movies(message)
        
        @self.bot.message_handler(commands=['myid'])
        def myid_command(message):
            """Show user ID - useful for admin setup"""
            user_id = message.from_user.id
            username = message.from_user.username or "Noma'lum"
            self.bot.reply_to(
                message,
                f"🆔 Sizning ID: `{user_id}`\n"
                f"👤 Username: @{username}\n\n"
                f"Admin sozlash uchun bu ID ni kodga qo'shing.",
                parse_mode='Markdown'
            )
            
        @self.bot.message_handler(commands=['index'])
        def index_command(message):
            if not self.is_admin(message.from_user.id) and not self.is_authenticated(message.from_user.id):
                self.bot.reply_to(
                    message, 
                    "❌ Bu funksiya faqat admin uchun!\n\n"
                    "Parol kiriting: <parol>"
                )
                return
            self.index_channel_with_pyrogram(message)
        
        @self.bot.message_handler(commands=['add'])
        def add_command(message):
            if not self.is_admin(message.from_user.id) and not self.is_authenticated(message.from_user.id):
                self.bot.reply_to(
                    message, 
                    "❌ Bu funksiya faqat admin uchun!\n\n"
                    "Parol kiriting: <parol>"
                )
                return
            self.add_movie_to_index(message)
            
        @self.bot.message_handler(content_types=['video', 'document', 'photo'])
        def handle_media(message):
            # Forward qilingan postlarni tekshirish
            if message.forward_from_chat:
                self.handle_forwarded_post(message)
            else:
                self.handle_movie_request(message)
            
        @self.bot.message_handler(func=lambda message: True)
        def handle_text(message):
            try:
                # Check if message has text
                if not hasattr(message, 'text') or not message.text:
                    return
                
                # Check if user entered admin password
                text = message.text.strip()
                if text == self.admin_password:
                    self.authenticated_users.add(message.from_user.id)
                    self.bot.reply_to(
                        message,
                        "✅ Parol to'g'ri! Indexlash funksiyalari ochildi.\n\n"
                        "Endi quyidagi funksiyalardan foydalanishingiz mumkin:\n"
                        "• /index - Kanalni indekslash\n"
                        "• /add <id> <nomi> - Kino qo'shish\n"
                        "• Kanal postini forward qiling"
                    )
                    logger.info(f"User {message.from_user.id} authenticated with password")
                    return
                
                # If not password, handle as movie request
                self.handle_movie_request(message)
            except Exception as e:
                logger.error(f"Error in handle_text: {e}")
                try:
                    self.bot.reply_to(message, f"❌ Xatolik yuz berdi: {str(e)}")
                except:
                    pass
    
    def start_message(self, message):
        welcome_text = f"""
🎬 Kino Botga Xush Kelibsiz!

📖 Foydalanish:
• Kino nomini yozing
• /search <nomi> - Qidirish
• /list - Barcha kinolar

🔧 Admin uchun:
• /index - Indekslash
• /add <id> <nomi> - Qo'shish
        """
        
        self.bot.send_message(message.chat.id, welcome_text)
    
    def search_movie_in_channel(self, movie_name):
        """Search for a movie in indexed channel data."""
        q = movie_name.lower().strip()
        if not self.index:
            self.index = self.load_index()
            if not self.index:
                logger.warning("Index is empty, cannot search")
                return None
        
        # Exact title match first
        for item in self.index:
            title = (item.get("title") or item.get("caption") or "").lower().strip()
            if title == q:
                logger.info(f"Exact match found: {item.get('title')}")
                return item
        
        # Partial match in title or caption
        matches = []
        for item in self.index:
            title = (item.get("title") or "").lower()
            caption = (item.get("caption") or "").lower()
            text = f"{title} {caption}".lower()
            
            if q in text:
                matches.append(item)
        
        if matches:
            logger.info(f"Partial match found: {matches[0].get('title')}")
            return matches[0]
        
        return None
    
    def handle_movie_request(self, message):
        """Handle user movie request with error handling"""
        try:
            movie_name = message.text.strip()
            
            if not movie_name or movie_name.startswith('/'):
                return
            
            # Check if index is empty
            if not self.index:
                self.index = self.load_index()
                if not self.index:
                    self.bot.reply_to(
                        message,
                        f"❌ Kanal hali indekslanmagan!\n\n"
                        f"Admin /index komandasini yuborishi kerak."
                    )
                    return
            
            searching_msg = self.bot.reply_to(message, f"🔍 '{movie_name}' qidirilmoqda...")
            
            try:
                movie = self.search_movie_in_channel(movie_name)
                
                if movie:
                    self.send_movie_to_user(message.chat.id, movie, searching_msg.message_id)
                else:
                    try:
                        self.bot.edit_message_text(
                            f"❌ '{movie_name}' topilmadi.\n\n"
                            f"/list komandasini yuboring",
                            chat_id=message.chat.id,
                            message_id=searching_msg.message_id
                        )
                    except:
                        pass
                    
            except Exception as e:
                logger.error(f"Error searching movie: {e}")
                try:
                    self.bot.edit_message_text(
                        f"❌ Qidiruvda xatolik yuz berdi.",
                        chat_id=message.chat.id,
                        message_id=searching_msg.message_id
                    )
                except:
                    pass
                    
        except Exception as e:
            logger.error(f"Error in handle_movie_request: {e}")
            try:
                self.bot.reply_to(message, "❌ Xatolik yuz berdi. Iltimos, keyinroq urinib ko'ring.")
            except:
                pass
    
    def send_movie_to_user(self, chat_id, movie, original_msg_id):
        """Forward movie post from channel using message_id."""
        try:
            movie_title = movie.get('title', 'Kino')
            self.bot.edit_message_text(
                f"✅ '{movie_title}' topildi!\n📤 Forward qilinmoqda...",
                chat_id=chat_id,
                message_id=original_msg_id
            )
            from_chat = f"@{self.channel_username}"
            self.bot.forward_message(chat_id, from_chat, movie["message_id"])
            logger.info(f"Forwarded message_id {movie['message_id']} to user {chat_id}")
            
            try:
                time.sleep(1)
                self.bot.delete_message(chat_id, original_msg_id)
            except:
                pass
        except Exception as e:
            logger.error(f"Error forwarding movie: {e}")
            try:
                self.bot.edit_message_text(
                    f"❌ Kino postini forward qilishda xatolik yuz berdi.\n\n"
                    f"Xatolik: {str(e)}\n\n"
                    f"Bot kanalga admin sifatida qo'shilganligini tekshiring.",
                    chat_id=chat_id,
                    message_id=original_msg_id
                )
            except:
                self.bot.send_message(chat_id, f"❌ Kino postini forward qilishda xatolik yuz berdi: {str(e)}")
    
    def list_movies(self, message):
        """List available movies from index with pagination"""
        try:
            if not self.index:
                self.index = self.load_index()
            
            if not self.index:
                self.bot.reply_to(message, "Kanal indekslanmagan yoki kinolar topilmadi.")
                return
            
            parts = message.text.split()
            page = 1
            if len(parts) > 1:
                try:
                    page = int(parts[1])
                except:
                    page = 1
            
            per_page = 10
            total_movies = len(self.index)
            total_pages = (total_movies + per_page - 1) // per_page
            
            if page < 1:
                page = 1
            if page > total_pages:
                page = total_pages
            
            start = (page - 1) * per_page
            end = min(start + per_page, total_movies)
            
            movie_list = f"📽️ Kanaldagi kinolar:\n"
            movie_list += f"📊 Jami: {total_movies} ta | Sahifa: {page}/{total_pages}\n\n"
            
            for i in range(start, end):
                item = self.index[i]
                title = item.get("title") or item.get("caption") or "No title"
                q = item.get("quality") or ""
                s = item.get("size") or ""
                
                movie_list += f"{i+1}. {title}"
                if s or q:
                    movie_list += f" ({s} {q})".strip()
                movie_list += "\n"
            
            keyboard = None
            if total_pages > 1:
                keyboard = telebot.types.InlineKeyboardMarkup()
                buttons = []
                
                if page > 1:
                    buttons.append(telebot.types.InlineKeyboardButton(
                        text="◀️ Oldingi",
                        callback_data=f"list_page_{page-1}"
                    ))
                
                if page < total_pages:
                    buttons.append(telebot.types.InlineKeyboardButton(
                        text="Keyingi ▶️",
                        callback_data=f"list_page_{page+1}"
                    ))
                
                if buttons:
                    keyboard.add(*buttons)
            
            if keyboard:
                self.bot.reply_to(message, movie_list, reply_markup=keyboard)
            else:
                self.bot.reply_to(message, movie_list)
                
        except Exception as e:
            logger.error(f"Error listing movies: {e}")
            self.bot.reply_to(message, f"Xatolik yuz berdi: {str(e)}")
    
    def search_from_channel(self, message):
        """Handle /search command"""
        try:
            parts = message.text.split(' ', 1)
            if len(parts) < 2:
                self.bot.reply_to(message, "Iltimos, kino nomini yozing:\n/search <kino nomi>")
                return
            
            movie_name = parts[1].strip()
            
            fake_message = type('obj', (object,), {
                'text': movie_name,
                'chat': message.chat,
                'message_id': message.message_id
            })()
            
            self.handle_movie_request(fake_message)
            
        except Exception as e:
            logger.error(f"Error in search command: {e}")
            self.bot.reply_to(message, "Qidiruvda xatolik yuz berdi.")
    
    def handle_forwarded_post(self, message):
        """Handle forwarded posts from channel - add to index"""
        try:
            if not self.is_admin(message.from_user.id) and not self.is_authenticated(message.from_user.id):
                self.bot.reply_to(
                    message, 
                    "❌ Indekslash faqat admin uchun!\n\n"
                    "Parol kiriting: <parol>"
                )
                return
            
            if not message.forward_from_chat:
                return
            
            forwarded_chat = message.forward_from_chat
            channel_name = self.channel_username.replace("@", "")
            
            if forwarded_chat.username != channel_name:
                return
            
            msg_id = message.forward_from_message_id
            caption = message.caption or message.text or ""
            
            file_type = "unknown"
            size = ""
            quality = ""
            
            if message.video:
                file_type = "video"
                if message.video.file_size:
                    size = f"{message.video.file_size / (1024*1024):.1f} MB"
            elif message.document:
                file_type = "document"
                if message.document.file_size:
                    size = f"{message.document.file_size / (1024*1024):.1f} MB"
            elif message.photo:
                file_type = "photo"
            
            txt = caption.lower()
            if "1080p" in txt or "full hd" in txt:
                quality = "1080p"
            elif "720p" in txt or "hd" in txt:
                quality = "720p"
            elif "480p" in txt:
                quality = "480p"
            
            exists = False
            for item in self.index:
                if item.get("message_id") == msg_id:
                    exists = True
                    break
            
            if not exists:
                new_item = {
                    "message_id": msg_id,
                    "title": caption[:100] if caption else "No title",
                    "caption": caption,
                    "type": file_type,
                    "size": size,
                    "quality": quality
                }
                self.index.append(new_item)
                self.save_index()
                
                self.bot.reply_to(
                    message,
                    f"✅ Kino indeksga qo'shildi!\n\n"
                    f"📝 Message ID: {msg_id}\n"
                    f"📌 Nomi: {caption[:50] if caption else 'No title'}\n"
                    f"📊 Jami kinolar: {len(self.index)}"
                )
                logger.info(f"Added movie to index: {msg_id} - {caption[:50]}")
            else:
                self.bot.reply_to(message, f"ℹ️ Bu kino allaqachon indeksda bor (ID: {msg_id})")
                
        except Exception as e:
            logger.error(f"Error handling forwarded post: {e}")
            self.bot.reply_to(message, f"❌ Xatolik: {str(e)}")
    
    def add_movie_to_index(self, message):
        """Add movie manually using /add command"""
        try:
            parts = message.text.split(' ', 2)
            if len(parts) < 3:
                self.bot.reply_to(
                    message,
                    "📋 Format: /add <message_id> <kino_nomi>\n\n"
                    "Misol: /add 123 Avengers Endgame"
                )
                return
            
            try:
                msg_id = int(parts[1])
            except ValueError:
                self.bot.reply_to(message, "❌ Message ID raqam bo'lishi kerak!")
                return
            
            movie_title = parts[2].strip()
            
            for item in self.index:
                if item.get("message_id") == msg_id:
                    self.bot.reply_to(message, f"ℹ️ Bu kino allaqachon indeksda bor!")
                    return
            
            new_item = {
                "message_id": msg_id,
                "title": movie_title,
                "caption": movie_title,
                "type": "video",
                "size": "",
                "quality": ""
            }
            self.index.append(new_item)
            self.save_index()
            
            self.bot.reply_to(
                message,
                f"✅ Kino qo'shildi!\n\n"
                f"📝 Message ID: {msg_id}\n"
                f"📌 Nomi: {movie_title}\n"
                f"📊 Jami: {len(self.index)} ta kino"
            )
            
        except Exception as e:
            logger.error(f"Error adding movie: {e}")
            self.bot.reply_to(message, f"❌ Xatolik: {str(e)}")
    
    def index_channel_with_pyrogram(self, message):
        """Index channel history using Pyrogram"""
        try:
            api_id = int(os.getenv("TG_API_ID", "0"))
            api_hash = os.getenv("TG_API_HASH")
            session_string = os.getenv("TG_SESSION")
            if not api_id or not api_hash or not session_string:
                self.bot.reply_to(
                    message,
                    "❌ Indekslash uchun quyidagi o'zgaruvchilar kerak:\n"
                    "• TG_API_ID\n"
                    "• TG_API_HASH\n"
                    "• TG_SESSION (session string)\n\n"
                    "Pyrogram o'rnatilgan bo'lishi ham zarur:\n"
                    "pip install pyrogram tgcrypto"
                )
                return
            
            from pyrogram import Client
            
            status_msg = self.bot.reply_to(message, f"⏳ @{self.channel_username} kanali indekslanmoqda, kuting...")
            app = Client(
                name="movie_bot_session",
                api_id=api_id,
                api_hash=api_hash,
                session_string=session_string,
                in_memory=True
            )
            
            with app:
                try:
                    chat = app.get_chat(self.channel_username)
                except Exception as e:
                    self.bot.edit_message_text(
                        f"❌ Kanal topilmadi: {e}",
                        chat_id=message.chat.id,
                        message_id=status_msg.message_id
                    )
                    return
                
                total = 0
                new_items = 0
                self.index = []
                
                self.bot.edit_message_text(
                    f"⏳ Kanal tekshirilmoqda...",
                    chat_id=message.chat.id,
                    message_id=status_msg.message_id
                )
                
                for msg in app.get_chat_history(chat.id, limit=5000):
                    total += 1
                    if msg.video or msg.document:
                        title = None
                        size = ""
                        quality = ""
                        cap = msg.caption or ""
                        
                        if msg.document and msg.document.file_name:
                            title = msg.document.file_name
                            if msg.document.file_size:
                                size = f"{msg.document.file_size / (1024*1024):.1f} MB"
                        elif msg.video:
                            if msg.video.file_name:
                                title = msg.video.file_name
                            if msg.video.file_size:
                                size = f"{msg.video.file_size / (1024*1024):.1f} MB"
                        
                        txt = (cap or title or "").lower()
                        if "1080p" in txt or "full hd" in txt:
                            quality = "1080p"
                        elif "720p" in txt or "hd" in txt:
                            quality = "720p"
                        elif "480p" in txt:
                            quality = "480p"
                        
                        item = {
                            "message_id": msg.id,
                            "title": title or cap or "No title",
                            "caption": cap,
                            "type": "video" if msg.video else "document",
                            "size": size,
                            "quality": quality
                        }
                        self.index.append(item)
                        new_items += 1
                
                self.save_index()
                self.bot.edit_message_text(
                    f"✅ Indekslash yakunlandi!\n\n"
                    f"📊 Jami tekshirildi: {total}\n"
                    f"🎬 Topilgan kino fayllar: {new_items}\n\n"
                    f"Endi /list yoki kino nomini yozib qidirishingiz mumkin!",
                    chat_id=message.chat.id,
                    message_id=status_msg.message_id
                )
        except ImportError:
            self.bot.reply_to(
                message,
                "❌ Pyrogram o'rnatilmagan!\n\n"
                "O'rnatish uchun:\npip install pyrogram tgcrypto"
            )
        except Exception as e:
            logger.error(f"Indexing error: {e}")
            self.bot.reply_to(message, f"❌ Indekslashda xatolik yuz berdi: {str(e)}")


# Flask routes
@app.route('/webhook', methods=['POST'])
def webhook():
    """Webhook endpoint - Telegram server bu yerga xabarlarni yuboradi"""
    if request.headers.get('content-type') == 'application/json':
        json_string = request.get_data().decode('utf-8')
        update = telebot.types.Update.de_json(json_string)
        if telegram_bot:
            telegram_bot.process_new_updates([update])
        return '', 200
    else:
        return 'Bad Request', 400


@app.route('/set_webhook', methods=['GET', 'POST'])
def set_webhook():
    """Webhook o'rnatish"""
    webhook_url = request.args.get('url') or request.form.get('url')
    if not webhook_url:
        return jsonify({
            'error': 'Webhook URL kerak',
            'usage': '/set_webhook?url=https://yourdomain.com/webhook'
        }), 400
    
    try:
        if telegram_bot:
            telegram_bot.bot.set_webhook(url=webhook_url)
            logger.info(f"Webhook o'rnatildi: {webhook_url}")
            return jsonify({
                'success': True,
                'message': f'Webhook muvaffaqiyatli o\'rnatildi: {webhook_url}'
            })
        else:
            return jsonify({'error': 'Bot topilmadi'}), 500
    except Exception as e:
        logger.error(f"Webhook o'rnatishda xatolik: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/delete_webhook', methods=['GET', 'POST'])
def delete_webhook():
    """Webhook o'chirish"""
    try:
        if telegram_bot:
            telegram_bot.bot.delete_webhook(drop_pending_updates=True)
            logger.info("Webhook o'chirildi")
            return jsonify({
                'success': True,
                'message': 'Webhook muvaffaqiyatli o\'chirildi'
            })
        else:
            return jsonify({'error': 'Bot topilmadi'}), 500
    except Exception as e:
        logger.error(f"Webhook o'chirishda xatolik: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/webhook_info', methods=['GET'])
def webhook_info():
    """Webhook ma'lumotlarini ko'rish"""
    try:
        if telegram_bot:
            info = telegram_bot.bot.get_webhook_info()
            return jsonify({
                'url': info.url or 'O\'rnatilmagan',
                'has_custom_certificate': info.has_custom_certificate,
                'pending_update_count': info.pending_update_count,
                'last_error_date': str(info.last_error_date) if info.last_error_date else None,
                'last_error_message': info.last_error_message or None,
                'max_connections': info.max_connections or None
            })
        else:
            return jsonify({'error': 'Bot topilmadi'}), 500
    except Exception as e:
        logger.error(f"Webhook info olishda xatolik: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/health', methods=['GET'])
def health():
    """Server holatini tekshirish"""
    return jsonify({
        'status': 'ok',
        'bot_loaded': telegram_bot is not None,
        'timestamp': datetime.now().isoformat()
    })


@app.route('/', methods=['GET'])
def index():
    """Asosiy sahifa"""
    return jsonify({
        'message': 'Telegram Bot Webhook Server',
        'endpoints': {
            '/webhook': 'POST - Telegram webhook endpoint',
            '/set_webhook?url=...': 'GET/POST - Webhook o\'rnatish',
            '/delete_webhook': 'GET/POST - Webhook o\'chirish',
            '/webhook_info': 'GET - Webhook ma\'lumotlari',
            '/health': 'GET - Server holati'
        }
    })


def init_bot():
    """Botni ishga tushirish"""
    global bot_instance, telegram_bot
    
    # Windows terminal encoding muammosini hal qilish
    import sys
    import io
    
    if sys.platform == 'win32':
        try:
            sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
            sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')
        except:
            pass
    
    # Bot token va sozlamalar
    BOT_TOKEN = os.getenv("BOT_TOKEN", "8500094262:AAG-cV_Q9ludLjRXbqRv8GSkqxwufH2TQug")
    CHANNEL_USERNAME = os.getenv("CHANNEL_USERNAME", "Hentailar_uz")
    ADMIN_USER_ID = int(os.getenv("ADMIN_USER_ID", "0")) if os.getenv("ADMIN_USER_ID", "0") != "0" else None
    
    # Bot yaratish
    bot_instance = AdvancedChannelMovieBot(BOT_TOKEN, CHANNEL_USERNAME, ADMIN_USER_ID)
    telegram_bot = bot_instance
    
    # Bot ulanishini tekshirish
    try:
        bot_info = bot_instance.bot.get_me()
        logger.info(f"Bot ulandi: @{bot_info.username}")
        print(f"✅ Bot ulandi: @{bot_info.username}")
    except Exception as e:
        logger.error(f"Bot ulanishda xatolik: {e}")
        print(f"❌ Bot ulanishda xatolik: {e}")
        return False
    
    logger.info("Bot webhook rejimida tayyor!")
    print("✅ Bot webhook rejimida tayyor!")
    return True


if __name__ == '__main__':
    # Botni ishga tushirish
    if not init_bot():
        print("❌ Botni ishga tushirishda xatolik!")
        exit(1)
    
    # Server port va host
    PORT = int(os.getenv('PORT', 5000))
    HOST = os.getenv('HOST', '0.0.0.0')
    
    print("=" * 60)
    print("🌐 Webhook Server Ishga Tushmoqda...")
    print(f"📍 Port: {PORT}")
    print(f"🌍 Host: {HOST}")
    print("=" * 60)
    print("\n📋 Webhook o'rnatish uchun:")
    print(f"   https://yourdomain.com/set_webhook?url=https://yourdomain.com/webhook")
    print("\n📋 Webhook ma'lumotlarini ko'rish:")
    print(f"   https://yourdomain.com/webhook_info")
    print("\n" + "=" * 60)
    
    # Flask server ishga tushirish
    # Production uchun waitress yoki gunicorn ishlatish tavsiya etiladi
    app.run(host=HOST, port=PORT, debug=False)

