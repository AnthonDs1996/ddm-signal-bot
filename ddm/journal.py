"""Jurnal paper: menyimpan usulan, menilai hasilnya, dan menulis pelajaran otomatis.

File (folder state/):
  signals.csv      satu baris per usulan, diperbarui saat terisi / selesai
  runtime.json     catatan kecil antar-run (hari yang sudah diputuskan, alarm yang sudah dikirim)
  PELAJARAN_OTOMATIS.md  satu paragraf per usulan yang selesai: apa yang terjadi dan kenapa
  LAPORAN.md       ringkasan statistik, dibuat ulang setiap run"""
import csv, json, os, datetime as dt
from .strategy import pip_of

STATE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'state')
FIELDS = ['id', 'created_utc', 'pair', 'side', 'order_type', 'price', 'sl', 'tp', 'expiry_utc', 'sl_pips', 'tp_pips',
          'mode', 'trend_d1', 'score_fade', 'score_trend', 'vs_sma50_h1', 'sma50_pattern', 'rsi_h1', 'rsi_stretched',
          'near_yday_hl', 'near_swing24', 'near_swing72', 'near_bollinger', 'm30_align', 'm15_align', 'rsi_m30', 'rsi_m15',
          'status', 'fill_utc', 'close_utc', 'result_pips', 'mfe_pips', 'mae_pips']
FEATURES = [('mode', 'fade', 'mode fade (melawan tren D1)'), ('sma50_pattern', 'True', 'posisi SMA50 H1 sesuai pola channel'),
            ('rsi_stretched', 'True', 'RSI H1 jenuh searah order'), ('near_yday_hl', 'True', 'entry dekat high/low kemarin'),
            ('near_swing24', 'True', 'entry dekat swing 24 jam'), ('near_swing72', 'True', 'entry dekat swing 72 jam'),
            ('near_bollinger', 'True', 'entry dekat Bollinger H1'), ('m30_align', 'True', 'M30 bergerak ke arah limit'),
            ('m15_align', 'True', 'M15 bergerak ke arah limit')]
T = '%Y-%m-%d %H:%M'


def path(name):
    return os.path.join(STATE, name)


def load():
    if not os.path.exists(path('signals.csv')):
        return []
    return list(csv.DictReader(open(path('signals.csv'))))


def save(rows):
    with open(path('signals.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, FIELDS)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, '') for k in FIELDS})


def runtime():
    try:
        return json.load(open(path('runtime.json')))
    except (OSError, ValueError):
        return {'decided': {}, 'alerts': {}}


def save_runtime(rt):
    json.dump(rt, open(path('runtime.json'), 'w'), indent=1, sort_keys=True)


def fmt_price(pair, x):
    return ('%.3f' if pair.endswith('JPY') else '%.5f') % float(x)


def add(rows, p):
    pid = '%s-%s' % (p['created_utc'].strftime('%Y%m%d'), p['pair'])
    r = {k: p.get(k, '') for k in FIELDS}
    r.update(id=pid, created_utc=p['created_utc'].strftime(T), expiry_utc=p['expiry_utc'].strftime(T), status='pending',
             price=fmt_price(p['pair'], p['price']), sl=fmt_price(p['pair'], p['sl']), tp=fmt_price(p['pair'], p['tp']))
    rows.append(r)
    return r


def active(rows, pair):
    return [r for r in rows if r['pair'] == pair and r['status'] in ('pending', 'filled')]


def update(r, h1, now):
    """Nilai satu usulan terhadap bar H1. Kembalikan teks peristiwa baru (terisi / selesai / kedaluwarsa) atau None."""
    pair = r['pair']; pip = pip_of(pair); sd = 1 if r['side'] == 'BUY' else -1
    p, slp, tpp = float(r['price']), float(r['sl']), float(r['tp'])
    created = dt.datetime.strptime(r['created_utc'], T); exp = dt.datetime.strptime(r['expiry_utc'], T)
    start = created.replace(minute=0)
    bars = [b for b in h1 if b[0] >= start]
    if r['status'] == 'pending':
        for b in bars:
            if b[0] >= exp:
                break
            if (sd == 1 and b[3] <= p) or (sd == -1 and b[2] >= p):
                r['status'] = 'filled'; r['fill_utc'] = b[0].strftime(T); break
        if r['status'] == 'pending':
            if now >= exp:
                r['status'] = 'expired'; r['close_utc'] = exp.strftime(T); r['result_pips'] = 0
                return 'expired'
            return None
        event = 'filled'
    else:
        event = None
    fill = dt.datetime.strptime(r['fill_utc'], T)
    mfe = mae = 0.0
    for b in [b for b in h1 if b[0] >= fill]:
        h, l = b[2], b[3]
        mfe = max(mfe, ((h - p) if sd == 1 else (p - l)) / pip)
        mae = max(mae, ((p - l) if sd == 1 else (h - p)) / pip)
        hit_sl = (l <= slp) if sd == 1 else (h >= slp)
        hit_tp = (h >= tpp) if sd == 1 else (l <= tpp)
        if hit_sl or hit_tp:  # jika keduanya dalam satu bar: SL dulu (konservatif, sama dengan backtest)
            r['status'] = 'loss' if hit_sl else 'win'
            r['result_pips'] = -int(r['sl_pips']) if hit_sl else int(r['tp_pips'])
            r['close_utc'] = b[0].strftime(T)
            r['mfe_pips'] = round(min(mfe, float(r['tp_pips']))); r['mae_pips'] = round(min(mae, float(r['sl_pips'])))
            return 'closed'
    r['mfe_pips'] = round(mfe); r['mae_pips'] = round(mae)
    return event


def _wr(rows):
    n = len(rows)
    return (100.0 * sum(r['status'] == 'win' for r in rows) / n) if n else None


def closed(rows):
    return [r for r in rows if r['status'] in ('win', 'loss')]


def compare(rows, key, val):
    c = closed(rows)
    yes = [r for r in c if str(r.get(key)) == val]; no = [r for r in c if str(r.get(key)) != val]
    return yes, no


def lesson(rows, r):
    """Teks pelajaran untuk satu usulan yang selesai."""
    pair = r['pair']; created = dt.datetime.strptime(r['created_utc'], T)
    fill = dt.datetime.strptime(r['fill_utc'], T); close = dt.datetime.strptime(r['close_utc'], T)
    win = r['status'] == 'win'
    lines = ['### %s %s %s -> %s %+d pip' % (r['id'], r['order_type'], r['price'], 'PROFIT' if win else 'LOSS', int(r['result_pips']))]
    lines.append('- Waktu: terisi %d jam setelah usulan, selesai %d jam setelah terisi.' % (
        (fill - created).total_seconds() // 3600, (close - fill).total_seconds() // 3600))
    if win:
        lines.append('- Sebelum TP, harga sempat melawan %s pip (dari SL %s).' % (r['mae_pips'], r['sl_pips']))
    else:
        lines.append('- Sebelum SL, harga sempat menguntungkan %s pip (dari TP %s).%s' % (
            r['mfe_pips'], r['tp_pips'], ' Pelajaran: sempat profit besar lalu berbalik.' if float(r['mfe_pips'] or 0) >= 30 else ''))
    lines.append('- Kondisi saat usulan: mode %s, tren D1 %s, harga di %s SMA50 H1, RSI H1 %s, M30 ke arah limit: %s, M15: %s, '
                 'dekat high/low kemarin: %s, dekat swing 24 jam: %s, dekat Bollinger: %s.' % (
                     r['mode'], r['trend_d1'], r['vs_sma50_h1'], r['rsi_h1'], _yn(r['m30_align']), _yn(r['m15_align']),
                     _yn(r['near_yday_hl']), _yn(r['near_swing24']), _yn(r['near_bollinger'])))
    if not win:
        if r['mode'] == 'fade':
            lines.append('- Dugaan sebab: mode fade melawan tren D1 %s, dan tren melanjutkan.' % r['trend_d1'])
        else:
            lines.append('- Dugaan sebab: mode searah, tetapi pasar berbalik (mean reversion).')
    notes = []
    for key, val, label in FEATURES:
        if str(r.get(key)) == val:
            yes, _ = compare(rows, key, val)
            if len(yes) >= 5:
                notes.append('%s: %d usulan, win rate %.0f%%' % (label, len(yes), _wr(yes)))
    if notes:
        lines.append('- Riwayat kondisi serupa: ' + '; '.join(notes) + '.')
    return '\n'.join(lines) + '\n'


def _yn(v):
    return 'ya' if str(v) == 'True' else 'tidak'


def append_lesson(text):
    p = path('PELAJARAN_OTOMATIS.md')
    if not os.path.exists(p):
        open(p, 'w').write('# Pelajaran otomatis\n\nDitulis bot setiap kali usulan selesai. Bahan tinjauan, bukan aturan.\n\n')
    open(p, 'a').write(text + '\n')


def findings(rows, cfg):
    """Cari kondisi yang win rate-nya jauh berbeda, dengan sampel cukup. Hasilnya kandidat aturan, wajib diuji dulu."""
    out = []
    for key, val, label in FEATURES:
        yes, no = compare(rows, key, val)
        if min(len(yes), len(no)) >= cfg['finding']['min_n_each_side']:
            d = _wr(yes) - _wr(no)
            if abs(d) >= cfg['finding']['min_diff_pct']:
                out.append((key, '%s: win rate %.0f%% (n=%d) vs %.0f%% (n=%d)' % (label, _wr(yes), len(yes), _wr(no), len(no))))
    return out


def health(rows, cfg):
    c = closed(rows)[-cfg['health']['window']:]
    if len(c) < cfg['health']['window']:
        return None
    w = sum(int(r['result_pips']) for r in c if r['status'] == 'win')
    l = -sum(int(r['result_pips']) for r in c if r['status'] == 'loss')
    pf = w / l if l else 99
    return pf, _wr(c), len(c)


def report(rows, cfg, now):
    c = closed(rows)
    L = ['# Laporan bot (dibuat otomatis %s UTC)' % now.strftime(T), '',
         'Total usulan: %d | aktif: %d | selesai: %d | kedaluwarsa: %d' % (
             len(rows), sum(r['status'] in ('pending', 'filled') for r in rows), len(c), sum(r['status'] == 'expired' for r in rows)), '']
    if c:
        w = sum(int(r['result_pips']) for r in c if r['status'] == 'win'); l = -sum(int(r['result_pips']) for r in c if r['status'] == 'loss')
        L.append('Win rate %.0f%% | net %+d pip | profit factor %s' % (_wr(c), w - l, ('%.2f' % (w / l)) if l else '-'))
        L += ['', '## Per pasangan', '| Pasangan | n | Win rate | Net pip |', '|---|---|---|---|']
        for pair in cfg['pairs']:
            x = [r for r in c if r['pair'] == pair]
            if x:
                L.append('| %s | %d | %.0f%% | %+d |' % (pair, len(x), _wr(x), sum(int(r['result_pips']) for r in x)))
        L += ['', '## Kondisi (bahan belajar)', '| Kondisi | Ya: n / win rate | Tidak: n / win rate |', '|---|---|---|']
        for key, val, label in FEATURES:
            yes, no = compare(rows, key, val)
            f = lambda g: '%d / %s' % (len(g), ('%.0f%%' % _wr(g)) if g else '-')
            L.append('| %s | %s | %s |' % (label, f(yes), f(no)))
    L += ['', 'Sampel kecil = anekdot. Kandidat aturan baru muncul hanya jika tiap sisi minimal %d usulan.' % cfg['finding']['min_n_each_side']]
    open(path('LAPORAN.md'), 'w').write('\n'.join(L) + '\n')
