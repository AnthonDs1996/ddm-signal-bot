"""Ambil harga. Sumber utama: Yahoo Finance (tanpa kunci). Cadangan: Twelve Data (jika TWELVEDATA_API_KEY ada).
Semua bar: (datetime UTC, open, high, low, close)."""
import json, os, time, urllib.request, urllib.parse, datetime as dt

UA = {'User-Agent': 'Mozilla/5.0'}


def _get(url):
    req = urllib.request.Request(url, headers=UA)
    return json.loads(urllib.request.urlopen(req, timeout=30).read())


def yahoo(pair, interval, rng):
    d = _get('https://query1.finance.yahoo.com/v8/finance/chart/%s=X?interval=%s&range=%s' % (pair, interval, rng))
    r = d['chart']['result'][0]
    q = r['indicators']['quote'][0]
    out = []
    for i, t in enumerate(r['timestamp']):
        v = (q['open'][i], q['high'][i], q['low'][i], q['close'][i])
        if None not in v:
            out.append((dt.datetime.utcfromtimestamp(t),) + tuple(v))
    return out


def twelvedata(pair, interval, size):
    key = os.environ.get('TWELVEDATA_API_KEY')
    if not key:
        raise RuntimeError('TWELVEDATA_API_KEY tidak ada')
    sym = pair[:3] + '/' + pair[3:]
    qs = urllib.parse.urlencode({'symbol': sym, 'interval': interval, 'outputsize': size, 'timezone': 'UTC', 'apikey': key})
    d = _get('https://api.twelvedata.com/time_series?' + qs)
    if d.get('status') != 'ok':
        raise RuntimeError('Twelve Data: %s' % d.get('message'))
    out = [(dt.datetime.strptime(v['datetime'][:19], '%Y-%m-%d %H:%M:%S'), float(v['open']), float(v['high']), float(v['low']), float(v['close']))
           for v in d['values']]
    return sorted(out)


def get_bars(pair):
    """Kembalikan (h1, m15, sumber). H1 sekitar 1 tahun (untuk tren D1 dan mode shadow), M15 5 hari."""
    try:
        return yahoo(pair, '1h', '1y'), yahoo(pair, '15m', '5d'), 'Yahoo'
    except Exception as e:
        err = e
    try:
        h1 = twelvedata(pair, '1h', 5000)
        time.sleep(8)  # batas paket gratis: 8 panggilan per menit
        return h1, twelvedata(pair, '15min', 500), 'Twelve Data'
    except Exception as e2:
        raise RuntimeError('Yahoo gagal (%s); Twelve Data gagal (%s)' % (err, e2))


def resample(bars, minutes):
    """Gabungkan bar menjadi timeframe lebih besar, misalnya M15 -> M30."""
    out = {}
    for t, o, h, l, c in bars:
        k = t.replace(minute=(t.minute // minutes) * minutes, second=0)
        if k not in out:
            out[k] = [k, o, h, l, c]
        else:
            out[k][2] = max(out[k][2], h); out[k][3] = min(out[k][3], l); out[k][4] = c
    return [tuple(v) for _, v in sorted(out.items())]
