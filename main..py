main.py
import telebot
import sqlite3
from telebot import types

# --- কনফিগারেশন ---
API_TOKEN = '7760663479:AAEHx2VrH3JNQ64BsfJDQzhEsH3TSL0hZDI'
bot = telebot.TeleBot(API_TOKEN)
ADMIN_ID = 8437032748 

# --- ডাটাবেজ ইঞ্জিন ---
def db_query(query, params=(), fetch=False):
    conn = sqlite3.connect('vanguard_ultra_v5.db', check_same_thread=False)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    try:
        cursor.execute(query, params)
        data = cursor.fetchall() if fetch else None
        conn.commit()
        return data
    except Exception as e:
        print(f"❌ Database Error: {e}")
        return None
    finally:
        conn.close()

def init_db():
    db_query('''CREATE TABLE IF NOT EXISTS users 
                (user_id INTEGER PRIMARY KEY, coins INTEGER DEFAULT 100, 
                 referred_by INTEGER, status TEXT DEFAULT 'active')''')
    db_query('''CREATE TABLE IF NOT EXISTS tasks 
                (id INTEGER PRIMARY KEY AUTOINCREMENT, owner_id INTEGER, link TEXT, 
                 type TEXT, reward INTEGER, total_needed INTEGER, completed_count INTEGER DEFAULT 0)''')
    db_query('''CREATE TABLE IF NOT EXISTS pending_proofs 
                (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, task_id INTEGER, photo_id TEXT)''')
    db_query('''CREATE TABLE IF NOT EXISTS completed_tasks (user_id INTEGER, task_id INTEGER)''')

init_db()

# --- কিবোর্ড ---
def main_menu():
    markup = types.ReplyKeyboardMarkup(row_width=2, resize_keyboard=True)
    markup.add('💰 Earn Coins', '🛒 Create Order')
    markup.add('📊 My Orders', '👤 Profile')
    markup.add('👥 Refer & Earn (1%)', '📞 Support')
    return markup

# --- মেইন হ্যান্ডলারস ---
@bot.message_handler(commands=['start'])
def start(message):
    user_id = message.from_user.id
    u_chk = db_query('SELECT status FROM users WHERE user_id = ?', (user_id,), fetch=True)
    
    if u_chk and u_chk[0]['status'] == 'banned':
        bot.send_message(message.chat.id, "❌ আপনি এই বট থেকে ব্যান হয়েছেন!")
        return

    args = message.text.split()
    referrer = int(args[1]) if len(args) > 1 and args[1].isdigit() and int(args[1]) != user_id else None

    if not u_chk:
        db_query('INSERT INTO users (user_id, coins, referred_by) VALUES (?, 100, ?)', (user_id, referrer))
        bot.send_message(message.chat.id, "🎁 স্বাগতম! ১০০ কয়েন বোনাস পেয়েছেন।", reply_markup=main_menu())
        if referrer:
            try: bot.send_message(referrer, "🎊 নতুন ইউজার আপনার লিংকে জয়েন করেছে! তার কাজ থেকে ১% কমিশন পাবেন।")
            except: pass
    else:
        bot.send_message(message.chat.id, "স্বাগতম!", reply_markup=main_menu())

# --- আর্নিং ও প্রুফ সিস্টেম ---
@bot.message_handler(func=lambda message: message.text == '💰 Earn Coins')
def earn_coins(message):
    task = db_query('''SELECT * FROM tasks WHERE completed_count < total_needed 
                       AND owner_id != ? 
                       AND id NOT IN (SELECT task_id FROM completed_tasks WHERE user_id = ?) 
                       LIMIT 1''', (message.from_user.id, message.from_user.id), fetch=True)
    if not task:
        bot.send_message(message.chat.id, "বর্তমানে কোনো কাজ নেই।")
        return
    
    t = task[0]
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("Link খুলুন 🔗", url=t['link']))
    markup.add(types.InlineKeyboardButton("স্ক্রিনশট দিন 📸", callback_data=f"p_{t['id']}"))
    bot.send_message(message.chat.id, f"📌 টাইপ: {str(t['type']).upper()}\n💰 রিওয়ার্ড: {t['reward']} কয়েন", reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith('p_'))
def ask_proof(call):
    t_id = call.data.split('_')[1]
    msg = bot.send_message(call.message.chat.id, "প্রুফ হিসেবে স্ক্রিনশটটি পাঠান:")
    bot.register_next_step_handler(msg, save_proof, t_id)

def save_proof(message, t_id):
    if message.content_type == 'photo':
        p_id = message.photo[-1].file_id
        db_query('INSERT INTO pending_proofs (user_id, task_id, photo_id) VALUES (?, ?, ?)', (message.from_user.id, t_id, p_id))
        db_query('INSERT INTO completed_tasks (user_id, task_id) VALUES (?, ?)', (message.from_user.id, t_id))
        bot.send_message(message.chat.id, "✅ প্রুফ জমা হয়েছে। অ্যাডমিন এপ্রুভ করলে কয়েন পাবেন।")
        
        m = types.InlineKeyboardMarkup()
        m.add(types.InlineKeyboardButton("চেক করুন 🔍", callback_data="adm_check"))
        bot.send_message(ADMIN_ID, f"🔔 নতুন প্রুফ! ইউজার: `{message.from_user.id}`", reply_markup=m, parse_mode="Markdown")
    else:
        bot.send_message(message.chat.id, "❌ ভুল! শুধু ফটো পাঠান।")

# --- অর্ডার সিস্টেম ---
@bot.message_handler(func=lambda message: message.text == '🛒 Create Order')
def create_order(message):
    m = types.InlineKeyboardMarkup()
    m.add(types.InlineKeyboardButton("YouTube Sub (100 ক.)", callback_data="ord_sub"),
          types.InlineKeyboardButton("YouTube View (50 ক.)", callback_data="ord_view"))
    bot.send_message(message.chat.id, "কি সার্ভিস নিতে চান?", reply_markup=m)

@bot.callback_query_handler(func=lambda call: call.data.startswith('ord_'))
def order_step_1(call):
    o_type = call.data.split('_')[1]
    msg = bot.send_message(call.message.chat.id, "চ্যানেল বা ভিডিও লিঙ্ক দিন:")
    bot.register_next_step_handler(msg, order_step_2, o_type)

def order_step_2(message, o_type):
    link = message.text.strip()
    msg = bot.send_message(message.chat.id, "কত সংখ্যা নিতে চান? (১০-৫০০)")
    bot.register_next_step_handler(msg, order_final, o_type, link)

def order_final(message, o_type, link):
    try:
        amount = int(message.text.strip())
        price = 100 if o_type == 'sub' else 50
        total_cost = price * amount
        
        user = db_query('SELECT coins FROM users WHERE user_id = ?', (message.from_user.id,), fetch=True)
        if user and user[0]['coins'] >= total_cost:
            db_query('UPDATE users SET coins = coins - ? WHERE user_id = ?', (total_cost, message.from_user.id))
            db_query('INSERT INTO tasks (owner_id, link, type, reward, total_needed) VALUES (?, ?, ?, ?, ?)',
                     (message.from_user.id, link, o_type, (price-20), amount))
            bot.send_message(message.chat.id, f"✅ অর্ডার সফল! {total_cost} কয়েন কাটা হয়েছে।")
        else:
            bot.send_message(message.chat.id, "❌ পর্যাপ্ত কয়েন নেই।")
    except:
        bot.send_message(message.chat.id, "❌ ভুল! শুধু সংখ্যা লিখুন।")

# --- রেফারেল ও সাপোর্ট হ্যান্ডলার (আপনার নতুন রিকোয়েস্ট) ---
@bot.message_handler(func=lambda message: message.text == '👥 Refer & Earn (1%)')
def refer_earn(message):
    bot_username = bot.get_me().username
    refer_link = f"https://t.me/{bot_username}?start={message.from_user.id}"
    
    msg = (f"👥 **রেফার করে ইনকাম করুন!**\n\n"
           f"আপনার বন্ধুদের ইনভাইট করুন এবং তারা প্রতিটি কাজ সম্পন্ন করলে আপনি পাবেন **১% লাইফটাইম কমিশন!**\n\n"
           f"🔗 আপনার রেফার লিঙ্ক:\n`{refer_link}`")
    
    bot.send_message(message.chat.id, msg, parse_mode="Markdown")

@bot.message_handler(func=lambda message: message.text == '📞 Support')
def support(message):
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("অ্যাডমিন হেল্পলাইন 💬", url=f"tg://user?id={ADMIN_ID}"))
    
    support_msg = ("❓ **যেকোনো সমস্যায় আমাদের সাপোর্ট টিমের সাথে যোগাযোগ করুন।**\n\n"
                   "পেমেন্ট প্রবলেম, টাস্ক এরর বা অন্য কোনো জিজ্ঞাসায় নিচের বাটনে ক্লিক করুন।")
    
    bot.send_message(message.chat.id, support_msg, reply_markup=markup)

# --- অ্যাডমিন মাস্টার প্যানেল ---
@bot.message_handler(commands=['admin'])
def admin_panel(message):
    if message.from_user.id != ADMIN_ID: return
    m = types.InlineKeyboardMarkup(row_width=2)
    m.add(types.InlineKeyboardButton("📸 প্রুফ চেক", callback_data="adm_check"),
          types.InlineKeyboardButton("🚫 ইউজার ব্যান", callback_data="adm_ban"),
          types.InlineKeyboardButton("✅ আনব্যান ইউজার", callback_data="adm_unban"),
          types.InlineKeyboardButton("💰 কয়েন এডিট", callback_data="adm_coin"),
          types.InlineKeyboardButton("📩 পার্সোনাল নোটিশ", callback_data="adm_msg"))
    bot.send_message(ADMIN_ID, "🛠 **এডমিন কন্ট্রোল প্যানেল**", reply_markup=m, parse_mode="Markdown")

@bot.callback_query_handler(func=lambda call: call.data.startswith('adm_'))
def admin_actions(call):
    if call.from_user.id != ADMIN_ID: return
    
    if call.data == "adm_check":
        p = db_query('SELECT * FROM pending_proofs LIMIT 1', fetch=True)
        if not p:
            bot.send_message(ADMIN_ID, "কোনো প্রুফ পেন্ডিং নেই।")
            return
        m = types.InlineKeyboardMarkup()
        m.add(types.InlineKeyboardButton("Approve ✅", callback_data=f"ap_{p[0]['id']}_{p[0]['user_id']}_{p[0]['task_id']}"),
              types.InlineKeyboardButton("Reject ❌", callback_data=f"rj_{p[0]['id']}"))
        bot.send_photo(ADMIN_ID, p[0]['photo_id'], caption=f"👤 ইউজার: `{p[0]['user_id']}`", reply_markup=m, parse_mode="Markdown")
    
    elif call.data == "adm_coin":
        msg = bot.send_message(ADMIN_ID, "ID এবং কয়েন দিন (ID:Amount):")
        bot.register_next_step_handler(msg, process_coin_edit)

def process_coin_edit(message):
    try:
        uid, amt = message.text.split(':')
        db_query("UPDATE users SET coins = coins + ? WHERE user_id = ?", (int(amt), uid.strip()))
        bot.send_message(ADMIN_ID, "✅ কয়েন আপডেট সফল!")
    except: bot.send_message(ADMIN_ID, "❌ ফরম্যাট ভুল!")

# --- এপ্রুভাল লজিক ---
@bot.callback_query_handler(func=lambda call: call.data.startswith(('ap_', 'rj_')))
def final_action(call):
    if call.from_user.id != ADMIN_ID: return
    d = call.data.split('_')
    
    if d[0] == 'ap':
        p_id, u_id, t_id = d[1], d[2], d[3]
        task = db_query('SELECT reward FROM tasks WHERE id = ?', (t_id,), fetch=True)
        rew = task[0]['reward'] if task else 0
        db_query('UPDATE users SET coins = coins + ? WHERE user_id = ?', (rew, u_id))
        
        # রেফার কমিশন
        ref = db_query('SELECT referred_by FROM users WHERE user_id = ?', (u_id,), fetch=True)
        if ref and ref[0]['referred_by']:
            com = max(1, int(rew * 0.01))
            db_query('UPDATE users SET coins = coins + ? WHERE user_id = ?', (com, ref[0]['referred_by']))
        
        db_query('UPDATE tasks SET completed_count = completed_count + 1 WHERE id = ?', (t_id,))
        db_query('DELETE FROM pending_proofs WHERE id = ?', (p_id,))
        bot.send_message(u_id, f"✅ কাজ এপ্রুভ হয়েছে! {rew} কয়েন পেলেন।")
    
    elif d[0] == 'rj':
        db_query('DELETE FROM pending_proofs WHERE id = ?', (d[1],))
    
    bot.delete_message(call.message.chat.id, call.message.message_id)
    bot.send_message(ADMIN_ID, "পরবর্তী প্রুফ দেখতে আবার /admin দিন।")

# --- মাই অর্ডারস ও প্রোফাইল ---
@bot.message_handler(func=lambda message: message.text == '📊 My Orders')
def my_orders(message):
    orders = db_query('SELECT * FROM tasks WHERE owner_id = ? ORDER BY id DESC', (message.from_user.id,), fetch=True)
    if not orders:
        bot.send_message(message.chat.id, "আপনার কোনো অর্ডার নেই।")
        return
    res = "📊 **আপনার অর্ডার হিস্ট্রি:**\n\n"
    for o in orders:
        res += f"🔹 {str(o['type']).upper()} | {o['completed_count']}/{o['total_needed']}\n🔗 {o['link']}\n\n"
    bot.send_message(message.chat.id, res, disable_web_page_preview=True)

@bot.message_handler(func=lambda message: message.text == '👤 Profile')
def profile(message):
    u = db_query('SELECT coins FROM users WHERE user_id = ?', (message.from_user.id,), fetch=True)
    coins = u[0]['coins'] if u else 0
    bot.send_message(message.chat.id, f"👤 প্রোফাইল:\n🆔 আইডি: `{message.from_user.id}`\n💰 ব্যালেন্স: {coins} কয়েন", parse_mode="Markdown")

print("🚀 Vanguard Super Master v5 Online!")
bot.infinity_polling()