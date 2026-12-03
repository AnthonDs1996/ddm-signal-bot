"""Hubungkan bot Telegram ke GitHub. Dijalankan OLEH ANDA di Terminal Mac (token tidak pernah lewat chat Claude).

Langkah sebelum menjalankan:
 1. Di Telegram, buka @BotFather, kirim /newbot, ikuti petunjuk, salin token-nya.
 2. Buka bot baru Anda di Telegram dan kirim pesan apa saja (misalnya /start).
 3. Jalankan dari folder bot:  python3 tools/setup_telegram.py

Skrip ini: meminta token (tidak ditampilkan saat diketik), mencari chat ID Anda, mengirim pesan tes,
lalu menyimpan keduanya sebagai GitHub Secret lewat perintah gh."""
import getpass, json, subprocess, time, urllib.request


def api(token, method, payload=None):
    url = 'https://api.telegram.org/bot%s/%s' % (token, method)
    data = json.dumps(payload).encode() if payload else None
    req = urllib.request.Request(url, data=data, headers={'Content-Type': 'application/json'})
    return json.loads(urllib.request.urlopen(req, timeout=30).read())


me = None
for attempt in range(3):
    token = getpass.getpass('Tempel token bot dari BotFather (tidak terlihat), lalu Enter: ').strip()
    if ':' not in token or len(token) < 40:
        print('Yang ditempel bukan token (panjangnya %d karakter, token sekitar 46 karakter dan memuat ":"). Salin ulang token dari BotFather.' % len(token))
        continue
    try:
        me = api(token, 'getMe')['result']
        break
    except Exception:
        print('Telegram menolak token itu (salah atau terpotong). Salin ulang token lengkap dari BotFather.')
if not me:
    raise SystemExit('Gagal 3 kali. Jalankan skrip ini lagi setelah menyalin token yang benar.')
print('Bot ditemukan: @%s' % me['username'])
chats = {}
print('Menunggu pesan ke bot (maks 3 menit). Kirim /start atau pesan apa saja ke @%s sekarang...' % me['username'])
for _ in range(36):
    for u in api(token, 'getUpdates').get('result', []):
        m = u.get('message') or u.get('my_chat_member') or {}
        c = m.get('chat')
        if c:
            chats[c['id']] = c.get('first_name') or c.get('title') or ''
    if chats:
        break
    time.sleep(5)
if not chats:
    raise SystemExit('Belum ada pesan ke bot. Kirim /start ke @%s di Telegram, lalu jalankan skrip ini lagi.' % me['username'])
chat_id = list(chats)[-1]
print('Chat ditemukan: %s' % chats[chat_id])
api(token, 'sendMessage', {'chat_id': chat_id, 'text': 'Tes dari Mac: bot diam-diam-merayap terhubung ke chat ini.'})
print('Pesan tes terkirim. Cek Telegram Anda.')
subprocess.run(['gh', 'secret', 'set', 'TELEGRAM_BOT_TOKEN', '--body', token], check=True)
subprocess.run(['gh', 'secret', 'set', 'TELEGRAM_CHAT_ID', '--body', str(chat_id)], check=True)
print('Selesai: token dan chat ID tersimpan sebagai GitHub Secret di repo ini.')
