"""Kirim pesan ke Telegram. Token dan chat ID hanya dibaca dari environment (GitHub Secrets), tidak pernah ditulis ke file."""
import json, os, urllib.request


def configured():
    return bool(os.environ.get('TELEGRAM_BOT_TOKEN') and os.environ.get('TELEGRAM_CHAT_ID'))


def send(text):
    if not configured():
        print('--- (Telegram belum diatur, pesan hanya dicetak) ---\n' + text)
        return False
    url = 'https://api.telegram.org/bot%s/sendMessage' % os.environ['TELEGRAM_BOT_TOKEN']
    for i in range(0, len(text), 3900):
        body = json.dumps({'chat_id': os.environ['TELEGRAM_CHAT_ID'], 'text': text[i:i + 3900],
                           'disable_web_page_preview': True}).encode()
        req = urllib.request.Request(url, data=body, headers={'Content-Type': 'application/json'})
        urllib.request.urlopen(req, timeout=30).read()
    return True
