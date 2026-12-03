"""Metode yang diturunkan dari channel "diam diam merayap" dan sudah dibacktest (analysis/sim4.py, sim5.py varian A).

Langkah:
1. Tren D1: close kemarin vs SMA20 harian dan kemiringannya (naik / turun / datar).
2. Rezim (shadow K=10): setiap hari dihitung trade virtual "fade" (melawan tren D1) dan "searah".
   Mode dipilih dari jumlah hasil 10 trade virtual terakhir yang sudah selesai; jika keduanya negatif, tidak ada usulan.
3. Order: limit 26 pip dari harga jam 05 UTC, SL 50, TP 100 (pasangan JPY), kedaluwarsa 48 jam.
4. Konteks multi-timeframe (D1, H1, M30, M15) dicatat sebagai informasi dan bahan belajar, BUKAN syarat,
   karena belum terbukti di backtest."""
import bisect, collections, datetime as dt


def pip_of(pair):
    return 0.01 if pair.endswith('JPY') else 0.0001


def daily(h1):
    d = collections.OrderedDict()
    for t, o, h, l, c in h1:
        k = t.date()
        if k not in d:
            d[k] = [o, h, l, c]
        else:
            d[k][1] = max(d[k][1], h); d[k][2] = min(d[k][2], l); d[k][3] = c
    return d


def trend(closes):
    if len(closes) < 25:
        return 0
    sma = sum(closes[-20:]) / 20
    sma_5 = sum(closes[-25:-5]) / 20
    if closes[-1] > sma and sma > sma_5:
        return 1
    if closes[-1] < sma and sma < sma_5:
        return -1
    return 0


def sma(values, n):
    return sum(values[-n:]) / n if len(values) >= n else None


def rsi(closes, n=14):
    if len(closes) < n + 1:
        return None
    g = l = 0.0
    for i in range(len(closes) - n, len(closes)):
        d = closes[i] - closes[i - 1]
        g += max(d, 0); l += max(-d, 0)
    return 100.0 if l == 0 else 100 - 100 / (1 + g / l)


def virtual_trade(h1, ts, i0, sd, pip, cfg, sl, tp):
    """Simulasi satu order limit dari bar i0. Hasil: None (belum selesai), ('exp', ...), atau ('x', isi, tutup, pips)."""
    if i0 >= len(h1) - 1:
        return None
    p = h1[i0][1] - sd * cfg['offset_pips'] * pip
    slp = p - sd * sl * pip; tpp = p + sd * tp * pip
    exp = h1[i0][0] + dt.timedelta(hours=cfg['expiry_hours'])
    f = None
    i = i0
    while i < len(h1) and h1[i][0] < exp:
        if (sd == 1 and h1[i][3] <= p) or (sd == -1 and h1[i][2] >= p):
            f = i; break
        i += 1
    if f is None:
        return ('exp', h1[i0][0], exp, 0) if i < len(h1) else None
    for j in range(f, len(h1)):
        h, l = h1[j][2], h1[j][3]
        if (l <= slp) if sd == 1 else (h >= slp):
            return ('x', h1[f][0], h1[j][0], -sl)
        if (h >= tpp) if sd == 1 else (l <= tpp):
            return ('x', h1[f][0], h1[j][0], tp)
    return None


def choose_mode(pair, h1, now, cfg, sl, tp):
    """Pendeteksi rezim shadow. Kembalikan (mode atau None, skor)."""
    pip = pip_of(pair); ts = [x[0] for x in h1]; D = daily(h1); days = [d for d in D if d < now.date()]
    res = {'fade': [], 'trend': []}
    for i, d in enumerate(days):
        t5 = dt.datetime.combine(d, dt.time(5))
        if t5.weekday() > 4:
            continue
        tr = trend([D[x][3] for x in days[:i]])
        if tr == 0:
            continue
        i0 = bisect.bisect_left(ts, t5)
        for m in ('fade', 'trend'):
            r = virtual_trade(h1, ts, i0, -tr if m == 'fade' else tr, pip, cfg, sl, tp)
            if r and r[0] == 'x' and r[2] < now:
                res[m].append(r[3] - 2)  # biaya 2 pip, sama dengan backtest
    k = cfg['shadow_k']
    score = {m: (sum(v[-k:]) if len(v) >= 5 else None) for m, v in res.items()}
    if None in score.values():
        return None, score
    best = max(score, key=score.get)
    return (best if score[best] > 0 else None), score


def momentum(bars, n=4):
    """Arah gerak beberapa bar terakhir: +1 naik, -1 turun, 0 datar."""
    if len(bars) < n + 1:
        return 0
    d = bars[-1][4] - bars[-1 - n][4]
    return 1 if d > 0 else (-1 if d < 0 else 0)


def propose(pair, h1, m15, m30, now, cfg):
    """Susun usulan untuk hari ini, atau kembalikan (None, alasan)."""
    pc = cfg['pairs'][pair]; sl, tp = pc['sl'], pc['tp']; pip = pip_of(pair)
    D = daily(h1); days = [d for d in D if d < now.date()]
    tr = trend([D[d][3] for d in days])
    if tr == 0:
        return None, 'tren D1 datar'
    mode, score = choose_mode(pair, h1, now, cfg, sl, tp)
    if not mode:
        return None, 'mode shadow negatif (fade %s, searah %s)' % (score['fade'], score['trend'])
    sd = -tr if mode == 'fade' else tr
    t5 = dt.datetime.combine(now.date(), dt.time(5))
    ref_bar = [b for b in h1 if b[0] == t5]
    ref = ref_bar[0][1] if ref_bar else h1[-1][4]
    entry = ref - sd * cfg['offset_pips'] * pip
    closes = [b[4] for b in h1]
    s50 = sma(closes, 50); r_h1 = rsi(closes)
    near = cfg['near_level_pips'] * pip
    yh, yl = D[days[-1]][1], D[days[-1]][2]
    last24, last72 = h1[-24:], h1[-72:]
    sw24 = (max(b[2] for b in last24), min(b[3] for b in last24))
    sw72 = (max(b[2] for b in last72), min(b[3] for b in last72))
    bb_mid = sma(closes, 20)
    bb_sd = (sum((c - bb_mid) ** 2 for c in closes[-20:]) / 20) ** 0.5
    bb_edge = bb_mid - sd * 2 * bb_sd  # Sell -> band atas, Buy -> band bawah
    r_m30 = rsi([b[4] for b in m30]); r_m15 = rsi([b[4] for b in m15])
    ctx = {
        'mode': mode,
        'trend_d1': {1: 'naik', -1: 'turun'}[tr],
        'score_fade': score['fade'], 'score_trend': score['trend'],
        'vs_sma50_h1': 'atas' if ref > s50 else 'bawah',
        'sma50_pattern': (sd == -1 and ref > s50) or (sd == 1 and ref < s50),
        'rsi_h1': round(r_h1) if r_h1 is not None else '',
        'rsi_stretched': r_h1 is not None and ((sd == 1 and r_h1 < 35) or (sd == -1 and r_h1 > 65)),
        'near_yday_hl': min(abs(entry - yh), abs(entry - yl)) <= near,
        'near_swing24': min(abs(entry - sw24[0]), abs(entry - sw24[1])) <= near,
        'near_swing72': min(abs(entry - sw72[0]), abs(entry - sw72[1])) <= near,
        'near_bollinger': abs(entry - bb_edge) <= near,
        'm30_align': momentum(m30) == -sd,  # pola pullback: harga sedang bergerak ke arah limit
        'm15_align': momentum(m15) == -sd,
        'rsi_m30': round(r_m30) if r_m30 is not None else '',
        'rsi_m15': round(r_m15) if r_m15 is not None else '',
    }
    p = {
        'pair': pair, 'side': 'BUY' if sd == 1 else 'SELL', 'order_type': 'Buy Limit' if sd == 1 else 'Sell Limit',
        'price': entry, 'sl': entry - sd * sl * pip, 'tp': entry + sd * tp * pip,
        'created_utc': now, 'expiry_utc': (ref_bar[0][0] if ref_bar else now) + dt.timedelta(hours=cfg['expiry_hours']),
        'sl_pips': sl, 'tp_pips': tp,
    }
    p.update(ctx)
    return p, None
